import _env  # noqa: F401
import sys
from PIL import Image
def snes4bpp_to_img(data, off, ntiles, cols=32, pal=None):
    rows=(ntiles+cols-1)//cols
    img=Image.new('P',(cols*8,rows*8))
    if pal is None:
        pal=[]
        for i in range(16):
            v=int(i*255/15); pal+=[v,v,v]
        pal+=[0]*(768-len(pal))
    img.putpalette(pal); px=img.load()
    for t in range(ntiles):
        base=off+t*32
        if base+32>len(data): break
        tx=(t%cols)*8; ty=(t//cols)*8
        for y in range(8):
            b0=data[base+y*2]; b1=data[base+y*2+1]
            b2=data[base+16+y*2]; b3=data[base+16+y*2+1]
            for x in range(8):
                m=7-x
                c=((b0>>m)&1)|(((b1>>m)&1)<<1)|(((b2>>m)&1)<<2)|(((b3>>m)&1)<<3)
                px[tx+x,ty+y]=c
    return img
if __name__=='__main__':
    f=sys.argv[1];off=int(sys.argv[2],0);n=int(sys.argv[3],0);out=sys.argv[4]
    d=open(f,'rb').read()
    img=snes4bpp_to_img(d,off,n)
    img=img.resize((img.width*2,img.height*2),Image.NEAREST)
    img.save(out); print(out,img.size)
