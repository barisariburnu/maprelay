import io
import json
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

p = Path("test-results/publication.json")
report = json.loads(p.read_text(encoding="utf-8"))
u = urllib.parse.urlsplit(report["publication"]["preview"])
params = dict(urllib.parse.parse_qsl(u.query))
west, south, east, north = params["bbox"].split(",")
params.update(version="1.3.0", crs="EPSG:4326", bbox=",".join([south, west, north, east]))
params.pop("srs")
url = urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, urllib.parse.urlencode(params), ""))
data = urllib.request.urlopen(url).read()
im = Image.open(io.BytesIO(data))
im.load()
assert len(im.convert("RGB").getcolors(im.width * im.height)) > 10
original = Image.open("test-results/wms-preview.png")
assert original.tobytes() == im.tobytes()
report["wms_1_3_axis_order_passed"] = True
p.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("PASS: WMS 1.3.0 EPSG:4326 axis order matches WMS 1.1.1 rendering")
