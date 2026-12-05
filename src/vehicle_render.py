"""Static, orthographic UV-textured O3D preview with depth buffer."""
import numpy as np
from PIL import Image

def raster(meshes,basis,center,scale,W,H):
    # Render at bounded resolution, then scale to canvas. No triangle skipping.
    ratio=min(1.,700/max(W,H));w=max(1,int(W*ratio));h=max(1,int(H*ratio));sc=scale*ratio
    buf=np.full((h,w,3),245,np.uint8);depth=np.full((h,w),-np.inf,np.float32)
    normal=np.cross(basis[:,0],basis[:,1]);normal/=max(np.linalg.norm(normal),1e-9)
    for _,xyz,_,v,f,materials,tex in meshes:
        q=np.column_stack(((xyz@basis-center)*[sc,-sc]+[w/2,h/2],xyz@normal))
        for i,j,k,mi in f:
            t=q[[i,j,k]];lo=np.maximum(np.floor(t[:,:2].min(0)).astype(int),0);hi=np.minimum(np.ceil(t[:,:2].max(0)).astype(int),[w-1,h-1])
            if np.any(lo>hi):continue
            a,b=t[1,:2]-t[0,:2],t[2,:2]-t[0,:2];det=a[0]*b[1]-a[1]*b[0]
            if abs(det)<1e-9:continue
            x,y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5-t[0,0],np.arange(lo[1],hi[1]+1)+.5-t[0,1]);u=(x*b[1]-y*b[0])/det;vv=(a[0]*y-a[1]*x)/det;s=1-u-vv;z=s*t[0,2]+u*t[1,2]+vv*t[2,2];sl=np.s_[lo[1]:hi[1]+1,lo[0]:hi[0]+1];mask=(u>=0)&(vv>=0)&(s>=0)&(z>depth[sl])
            if not mask.any():continue
            uv=v[[i,j,k],6:8];xy=(s[mask,None]*uv[0]+u[mask,None]*uv[1]+vv[mask,None]*uv[2])%1;im=tex[mi];col=im[(xy[:,1]*im.shape[0]).astype(int),(xy[:,0]*im.shape[1]).astype(int)];valid=col[:,3]>96;mask[mask]=valid
            light=.65+.35*abs(np.mean(v[[i,j,k],3:6],0)@np.array([.3,.8,.52]));buf[sl][mask]=(col[valid,:3]*light*np.array(materials[mi][0][:3])).clip(0,255).astype(np.uint8);depth[sl][mask]=z[mask]
    return Image.fromarray(buf).resize((W,H),Image.Resampling.BILINEAR)
