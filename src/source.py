from references import *
import cv2 as cv
import numpy as np
from PIL import Image,ImageOps
Path('cache/source').mkdir(exist_ok=True)
for i in ids:
    t=original(i)['source']
    p=Path(f'cache/source/{i}.jpg')
    im=ImageOps.exif_transpose(Image.open(t['file'])).rotate(t['rotation_after_exif_ccw'],expand=True)
    out=cv.warpPerspective(np.asarray(im),np.array(t['cleaned_to_oriented_source']),tuple(t['size']),flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP)
    Image.fromarray(out).save(p,quality=97,subsampling=0)
