"""Descriptive independent-draw Wilson and Newcombe score intervals for the fixed panels."""
from math import sqrt

def wilson(k, n):
    if not n:
        return (None, None)
    z = 1.959963984540054
    p = k/n
    d = 1+z*z/n
    mid = (p+z*z/(2*n))/d
    width = z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return max(0.,mid-width), min(1.,mid+width)

def difference(ka, na, kc, nc):
    if not na or not nc:
        return (None, None, None)
    a,c = ka/na,kc/nc
    la,ua = wilson(ka,na)
    lc,uc = wilson(kc,nc)
    d = c-a
    return d,d-sqrt((c-lc)**2+(ua-a)**2),d+sqrt((uc-c)**2+(a-la)**2)
