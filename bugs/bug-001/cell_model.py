# Two 1000 mAh Li-ion pouch cells in parallel feeding the measured board load (bug-001 sweep 2026-12-13).
import numpy as np
# measured: volts at the board -> supply amps, VMOT (both windings held)
V=[2.54,2.63,2.72,2.81,2.91,3.00,3.11,3.20,3.30,3.41,3.51,3.61,3.72,3.82,3.93,4.03,4.13,4.24,4.34,4.44]
I=[1.42,1.65,1.85,2.07,2.33,2.50,2.70,2.86,2.73,2.67,2.62,2.51,2.37,2.26,2.16,2.08,2.01,1.95,1.91,1.83]
M=[6.19,6.75,7.30,7.81,8.26,8.67,9.05,9.39,9.64,9.84,9.96,9.98,10.00,10.02,10.01,10.01,10.03,10.02,10.03,10.06]
# typical LiCoO2 pouch open-circuit voltage over state of charge (rest)
S=[0,5,10,20,30,40,50,60,70,80,90,100]
O=[3.00,3.45,3.68,3.74,3.77,3.79,3.82,3.87,3.92,3.98,4.06,4.20]
def point(ocv,R):
    v=np.linspace(2.54,4.44,4000); f=v+np.interp(v,V,I)*R-ocv
    k=np.where(f>=0)[0]
    if len(k)==0 or k[0]==0: return None
    vb=v[k[0]]; return vb,np.interp(vb,V,I),np.interp(vb,V,M)/10.0
def rmul(s):   # resistance rises at the low end
    return np.interp(s,[0,10,20,100],[2.0,1.5,1.0,1.0])
for name,R in (('measured, 2 cells 0.10 ohm',0.10),('one cell 0.20 ohm',0.20),('cold or aged x2: 0.20',0.20),('0.30 ohm',0.30)):
    print(name)
    for s in (100,80,60,50,40,30,20,10,5):
        ocv=np.interp(s,S,O); r=R*rmul(s); p=point(ocv,r)
        if p: print(f'  {s:3d} %  rest {ocv:.2f} V  R {r:.2f}  board {p[0]:.2f} V  {p[1]:.2f} A  per cell {p[1]/2:.2f} A  torque {p[2]*100:.0f} %')
        else: print(f'  {s:3d} %  rest {ocv:.2f} V  below the sweep (boost fails)')
for R in (0.10,0.15,0.20,0.30):
    print('full torque needs rest >=',round(3.51+2.62*R,2),'V at',R,'ohm; 90 % torque rest >=',round(3.11+2.70*R,2))
