"""Classifier and regression models, GMM domain and probability calibration."""
import numpy as np
from scipy.special import logsumexp, expit, logit
from scipy.stats import norm
from sklearn.mixture import GaussianMixture
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import (RandomForestClassifier,RandomForestRegressor,
                              HistGradientBoostingClassifier,HistGradientBoostingRegressor)
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import brier_score_loss

EPS=1e-6
MODELS=["Prevalence","Logistic/Ridge","RF","HGB","GMR","GMM-MoE"]

def clipped(p): return np.clip(np.asarray(p),EPS,1-EPS)
def entropy(p):
    p=clipped(p); return -(p*np.log2(p)+(1-p)*np.log2(1-p))
def prior(y,w=None):
    w=np.ones(len(y)) if w is None else np.asarray(w)
    return (float(np.sum(w*y))+.5)/(float(w.sum())+1)

class Constant:
    def __init__(self,p): self.p=p
    def predict_proba(self,x):
        p=np.full(len(x),self.p); return np.c_[1-p,p]

def classifier(name,x,y,h,cfg,w=None):
    if np.unique(y).size<2: return Constant(prior(y,w))
    s=cfg["seed"]
    if name=="Logistic/Ridge":
        m=LogisticRegression(C=h,max_iter=500)
    elif name=="RF":
        m=RandomForestClassifier(n_estimators=cfg["trees"],min_samples_leaf=int(h),
                                 n_jobs=cfg["jobs"],random_state=s)
    elif name=="HGB":
        m=HistGradientBoostingClassifier(max_iter=cfg["boost_iter"],max_leaf_nodes=int(h),
                                          l2_regularization=1,early_stopping=False,random_state=s)
    else: raise ValueError(name)
    m.fit(x,y,sample_weight=w)
    return m

def regressor(name,x,y,h,cfg,w=None):
    s=cfg["seed"]
    if name=="Logistic/Ridge": m=Ridge(alpha=1)
    elif name=="RF": m=RandomForestRegressor(n_estimators=cfg["trees"],min_samples_leaf=int(h),
                                             n_jobs=cfg["jobs"],random_state=s)
    elif name=="HGB": m=HistGradientBoostingRegressor(max_iter=cfg["boost_iter"],max_leaf_nodes=int(h),
                                                     l2_regularization=1,early_stopping=False,random_state=s)
    else: raise ValueError(name)
    m.fit(x,y,sample_weight=w)
    return m

def hp_grid(name,cfg,tune=True):
    default={"Logistic/Ridge":1.0,"RF":10,"HGB":15}
    if name not in default: return [None]
    return cfg["grid"][name] if tune and cfg["tune"] else [default[name]]

def select_hp(name,X,y,inner,cfg):
    rows=[]
    for h in hp_grid(name,cfg,True):
        scores=[]
        for a,b in inner:
            sc=StandardScaler().fit(X[a])
            m=classifier(name,sc.transform(X[a]),y[a],h,cfg)
            scores.append(brier_score_loss(y[b],m.predict_proba(sc.transform(X[b]))[:,1]))
        rows.append((h,float(np.mean(scores)) if scores else np.nan))
    valid=[v for v in rows if np.isfinite(v[1])]
    best=min(valid,key=lambda v:v[1])[0] if valid else hp_grid(name,cfg,False)[0]
    return best,rows

def fit_gmm(X,cfg):
    models=[]; rows=[]
    for k in range(1,min(cfg["max_components"],max(1,len(X)//20))+1):
        m=GaussianMixture(n_components=k,covariance_type="full",reg_covar=cfg["gmm_reg"],
                          max_iter=250,n_init=cfg["gmm_n_init"],random_state=cfg["seed"]).fit(X)
        bic=m.bic(X); models.append((bic,m)); rows.append(dict(k=k,bic=bic,converged=bool(m.converged_)))
    return min(models,key=lambda v:v[0])[1],rows

def gmr_predict(g,X,ym,ys,threshold):
    """p(log10 CF | X), with Schur-complement conditional variances."""
    logs=[]; means=[]; sigmas=[]
    for w,mu,cov in zip(g.weights_,g.means_,g.covariances_):
        xx,xy,yy=cov[:-1,:-1],cov[:-1,-1],cov[-1,-1]
        delta=X-mu[:-1]
        solved=np.linalg.solve(xx,delta.T).T
        ld=np.linalg.slogdet(xx)[1]
        logs.append(np.log(w)-.5*(np.sum(solved*delta,axis=1)+ld+X.shape[1]*np.log(2*np.pi)))
        means.append(ym+ys*(mu[-1]+solved@xy))
        sigmas.append(ys*np.sqrt(max(yy-xy@np.linalg.solve(xx,xy),1e-10)))
    lw=np.array(logs).T
    w=np.exp(lw-logsumexp(lw,axis=1)[:,None])
    mu=np.array(means).T; sd=np.array(sigmas)
    p=np.sum(w*norm.sf((np.log10(threshold)-mu)/sd),axis=1)
    mean=np.sum(w*mu,axis=1)
    def quantile(q):
        a=(mu-10*sd).min(axis=1); b=(mu+10*sd).max(axis=1)
        for _ in range(45):
            mid=(a+b)/2
            cdf=np.sum(w*norm.cdf((mid[:,None]-mu)/sd),axis=1)
            a=np.where(cdf<q,mid,a);b=np.where(cdf>=q,mid,b)
        return (a+b)/2
    return dict(p=p,reg=mean,native_lo=quantile(.05),native_hi=quantile(.95),
                pred_sd=np.sqrt(np.maximum(np.sum(w*(sd**2+mu**2),axis=1)-mean**2,0)))

def fit_predict(name,xfit,yfit,zfit,xcal,xtest,h,cfg,domain,threshold):
    """Returns raw classification probabilities and log10 regression predictions on both sets."""
    queries=np.vstack([xcal,xtest]); extra=[]
    if name=="Prevalence":
        res=dict(p=np.full(len(queries),prior(yfit)),reg=np.full(len(queries),np.median(zfit)))
    elif name in ("Logistic/Ridge","RF","HGB"):
        clf=classifier(name,xfit,yfit,h,cfg)
        reg=regressor(name,xfit,zfit,h,cfg)
        res=dict(p=clf.predict_proba(queries)[:,1],reg=reg.predict(queries))
    elif name=="GMR":
        m,s=zfit.mean(),max(zfit.std(),1e-8)
        g,extra=fit_gmm(np.c_[xfit,(zfit-m)/s],cfg)
        res=gmr_predict(g,queries,m,s,threshold)
    elif name=="GMM-MoE":
        w=domain.predict_proba(xfit); wq=domain.predict_proba(queries)
        p=np.zeros(len(queries)); r=np.zeros(len(queries))
        for k in range(w.shape[1]):
            sw=np.maximum(w[:,k],1e-8)
            c=classifier("Logistic/Ridge",xfit,yfit,1,cfg,sw)
            rr=regressor("Logistic/Ridge",xfit,zfit,1,cfg,sw)
            p+=wq[:,k]*c.predict_proba(queries)[:,1];r+=wq[:,k]*rr.predict(queries)
        res=dict(p=p,reg=r)
    else: raise ValueError(name)
    return ({k:v[:len(xcal)] for k,v in res.items()},
            {k:v[len(xcal):] for k,v in res.items()},extra)

def probability_calibration(raw_cal,ycal,raw_test):
    """Platt-type sigmoid on log odds; no calibration using test observations."""
    if len(np.unique(ycal))<2 or np.std(raw_cal)<1e-9:
        return raw_cal,raw_test,"identity",np.nan,np.nan
    m=LogisticRegression(C=1,max_iter=500).fit(logit(clipped(raw_cal)).reshape(-1,1),ycal)
    return (m.predict_proba(logit(clipped(raw_cal)).reshape(-1,1))[:,1],
            m.predict_proba(logit(clipped(raw_test)).reshape(-1,1))[:,1],
            "sigmoid",m.intercept_[0],m.coef_[0,0])

def conformal_radius(y,p,coverage=.9):
    """Finite sample residual order statistic; exchangeability needed for theoretical coverage."""
    e=np.sort(np.abs(y-p))
    k=int(np.ceil((len(e)+1)*coverage))
    return e[k-1] if k<=len(e) else np.inf

def threshold_for_sensitivity(y,p,target=.9):
    pos=np.sort(p[y==1])
    if not len(pos): return .5
    # Highest observed threshold retaining at least requested fraction of calibration positives.
    return float(pos[len(pos)-int(np.ceil(target*len(pos)))])
