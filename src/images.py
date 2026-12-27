from common import *
import numpy as np, cv2 as cv
from PIL import Image,ImageOps,ImageDraw
def inventory():
    items=[]
    for p in sorted(Path('photos').glob('*.JPG')):
        im=Image.open(p)
        items.append(dict(file=str(p),sha256=sha(p),size=im.size,orientation=im.getexif().get(274),bytes=p.stat().st_size))
    save('archive/inventory.json',items)

def crop(i, rotation=None, preserve_frame=False):
    p=Path(f'photos/IMG_{i}.JPG')
    deg=cfg['rotations_ccw'][str(int(i))] if rotation is None else rotation
    raw=np.array(ImageOps.exif_transpose(Image.open(p)).rotate(deg,expand=True))
    h,w=raw.shape[:2]
    small=cv.resize(raw,(w//4,h//4),interpolation=cv.INTER_AREA)
    r,g,b=cv.split(cv.GaussianBlur(small,(9,9),0))
    mask=np.uint8((r>125)&(r.astype(float)+6>g))*255
    mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((17,17),np.uint8))
    contours=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]
    c=max(contours,key=cv.contourArea) if contours else np.int32([[[0,0]],[[w//4,0]],[[w//4,h//4]],[[0,h//4]]])
    hull=cv.convexHull(c)
    poly=cv.approxPolyDP(hull,.018*cv.arcLength(hull,True),True).reshape(-1,2)
    quad=poly if len(poly)==4 else cv.boxPoints(cv.minAreaRect(c))
    pts=quad.astype('float32')*4
    pts=pts[np.argsort(np.arctan2(*(pts-pts.mean(0)).T[::-1]))]
    pts=np.roll(pts,-np.argmin(pts.sum(1)),axis=0)
    if i in cfg.get('corners',{}):pts=np.array(cfg['corners'][i],np.float32)
    pts=pts.mean(0)+(pts-pts.mean(0))*1.022
    pts=np.clip(pts,[0,0],[w-1,h-1]).astype("float32")
    if preserve_frame:
        pts=np.float32([[0,0],[w,0],[w,h],[0,h]])
    a,b,c,d=np.linalg.norm(pts-np.roll(pts,1,axis=0),axis=1)
    W,H=int(max(b,d)),int(max(a,c))
    if min(W,H)<64:
        W,H=w,h
        pts=np.float32([[0,0],[w,0],[w,h],[0,h]])
    M=cv.getPerspectiveTransform(pts,np.float32([[0,0],[W,0],[W,H],[0,H]]))
    out=cv.warpPerspective(raw,M,(W,H),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
    # A mild luminance-only adjustment preserves paper hue and marks.
    ycc=cv.cvtColor(out,cv.COLOR_RGB2YCrCb)
    y=ycc[:,:,0]
    light=cv.GaussianBlur(cv.resize(y,(48,48)),(11,11),0)
    correction=np.clip(np.percentile(light,80)-light.astype(float),-8,18)
    ycc[:,:,0]=np.clip((y.astype(float)-128)*1.055+130+cv.resize(correction,(W,H))*.45,0,255)
    final=Image.fromarray(cv.cvtColor(ycc,cv.COLOR_YCrCb2RGB))
    final.save(image(i),quality=96,subsampling=0)
    final.thumbnail((1600,1600))
    final.save(f'archive/previews/{i}.jpg',quality=92)
    return dict(file=str(p),rotation_after_exif_ccw=deg,oriented_source_size=[w,h],size=[W,H],cleaned_to_oriented_source=np.linalg.inv(M).tolist(),sha256=sha(image(i)),source_sha256=sha(p))
def sheet():
    sheet=Image.new('RGB',(1280,6*259),'#333333')
    for n,i in enumerate(ids):
        im=Image.open(f'archive/previews/{i}.jpg');im.thumbnail((318,239))
        x,y=n%4*320,n//4*259
        sheet.paste(im,(x,y));ImageDraw.Draw(sheet).text((x,y+239),i,fill='white')
    sheet.save('cache/sheet.jpg',quality=90)
if __name__=='__main__':
    if not Path('archive/inventory.json').exists():inventory()
    save('archive/transforms.json',{i:crop(i) for i in ids})
    sheet()
