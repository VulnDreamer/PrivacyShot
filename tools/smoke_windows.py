from PIL import Image,ImageDraw,ImageFont
from playwright.sync_api import sync_playwright
from pathlib import Path
import qrcode,zipfile,io,sys,subprocess
out=Path("preview")
out.mkdir(exist_ok=True)
files=[]
for i,title in enumerate(["订单详情","配送信息","电子凭证"]):
 im=Image.new("RGB",(1020,560),"white")
 d=ImageDraw.Draw(im)
 def line(x,y,s,size,color="#192645"):
  d.text((x,y),s,font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",size),fill=color)
 d.rectangle((0,0,1020,106),"#193e9d")
 line(44,26,title,36,"white")
 line(785,36,"DEMO   /   0"+str(i+1),24,"#dae6ff")
 line(46,144,"收件人信息",30)
 line(46,219,"13812345678",32)
 line(46,291,"demo@example.com",32)
 line(46,365,"配送方式    标准快递",26,"#56647f")
 d.line((46,448,974,448),"#dae1ef",2)
 line(46,478,"示例订单    ·    仅供预览",24,"#596887")
 im.paste(qrcode.make("sample-"+str(i)).convert("RGB"),(678,135))
 path=out/(title+".png")
 im.save(path);files.append(str(path.resolve()))
server=subprocess.Popen(sys.argv[1:]+["serve","--port","0"],stdout=subprocess.PIPE)
try:
 url=server.stdout.readline().decode().split(" at ")[1].split()[0]
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel="msedge",headless=True)
  p=b.new_page(locale="zh-CN",viewport={"width":1360,"height":850})
  p.on("pageerror",lambda e:print("ERROR",e))
  p.goto(url)
  p.screenshot(path="preview/home.png")
  p.locator("#file").set_input_files(files)
  p.wait_for_selector("#verify:enabled",timeout=60000)
  print(p.locator("#stats").inner_text(),p.locator("#status").inner_text())
  assert "QR 1" in p.locator("#stats").inner_text()
  p.click("#zoom")
  p.click("#zoom")
  p.click("#verify")
  p.wait_for_selector("#approve:enabled")
  print(p.locator("#status").inner_text())
  p.screenshot(path="preview/checked.png")
  p.on("dialog",lambda d:d.accept())
  p.click("#approve")
  p.wait_for_selector("#detectBtn:enabled")
  p.screenshot(path="preview/work.png")
  p.set_viewport_size({"width":390,"height":844})
  p.screenshot(path="preview/mobile.png",full_page=True)
  assert p.evaluate("document.documentElement.scrollWidth<=390")
  p.set_viewport_size({"width":1360,"height":850})
  with p.expect_download() as get:
   p.click("#zip")
  with zipfile.ZipFile(get.value.path()) as z:
   assert z.namelist()==["PrivacyShot-01.png"]
   masked=Image.open(io.BytesIO(z.read(z.namelist()[0])))
   assert masked.getpixel((820,270))==(0,0,0)
  p.locator("#list button").first.click()
  p.click("#verify")
  r=p.locator("#cv").bounding_box()
  p.mouse.click(r["x"]+r["width"]*.14,r["y"]+r["height"]*.43)
  assert p.locator("#zip").is_disabled()
  p.click("#verify")
  p.wait_for_selector("#approve:enabled")
  print(p.locator("#status").inner_text())
  assert "仍发现" in p.locator("#status").inner_text()
  p.screenshot(path="preview/warning.png")
  assert p.locator("#zip").is_disabled()
  b.close()
finally:
 server.terminate();server.wait()
