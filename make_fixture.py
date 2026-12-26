"""Generate an original, local synthetic corpus with independently known OCR labels."""
import argparse, json
from pathlib import Path
import pymupdf as fitz

SAMPLES = [
 ("en", 22, 0.0, 0, "Project ORCHID uses 19 sensor nodes.\nThe calibration interval is 47 minutes."),
 ("en", 12, 0.0, 0, "Project MAPLE contains 73 test samples.\nThe baseline measurement is 18 milliseconds."),
 ("ko", 22, 0.0, 0, "프로젝트 난초의 센서는 열아홉 개입니다.\n교정 주기는 사십칠 분입니다."),
 ("ko", 12, 0.0, 0, "프로젝트 단풍의 표본은 칠십삼 개입니다.\n기준 측정 시간은 십팔 밀리초입니다."),
 ("en", 15, 0.45, 0, "Project LANTERN runs at 31 volts.\nThe reference temperature is 26 degrees."),
 ("ko", 15, 0.45, 0, "프로젝트 등불의 기준 전압은 삼십일 볼트입니다.\n기준 온도는 이십육 도입니다."),
 ("en", 18, 0.0, 90, "Project TULIP stores 41 records.\nThe retry interval is 62 seconds."),
 ("ko", 18, 0.0, 90, "프로젝트 튤립의 기록은 사십일 개입니다.\n재시도 주기는 육십이 초입니다."),
]
HOLDOUT = [
 ("en", 16, 0.1, 0, "The ZEBRA test rig needs 58 bolts.\nCheck torque before changing the load."),
 ("ko", 16, 0.1, 0, "얼룩말 시험 장비에는 쉰여덟 개의 볼트가 필요합니다.\n하중을 바꾸기 전에 토크를 확인합니다."),
 ("en", 14, 0.25, 180, "The COBALT report has 92 rows.\nThe quality limit is 14 percent."),
 ("ko", 14, 0.25, 180, "코발트 보고서에는 아흔두 개의 행이 있습니다.\n품질 한계는 십사 퍼센트입니다."),
 ("en", 11, 0.3, 270, "Project SILVER uses a 36 watt lamp.\nIts control switch is green."),
 ("ko", 11, 0.3, 270, "은빛 프로젝트는 삼십육 와트 전등을 사용합니다.\n제어 스위치는 녹색입니다."),
 ("en", 20, 0.0, 90, "The COPPER archive has 28 folders.\nThe refresh period is 12 hours."),
 ("ko", 20, 0.0, 90, "구리 보관함에는 스물여덟 개의 폴더가 있습니다.\n갱신 주기는 열두 시간입니다."),
]
PDF_TEXT = [
 ("alpha.pdf", [
  "Delta sensor calibration interval is exactly 47 minutes. Calibration must use the ORCHID reference.",
  "Delta sensor connector series is K42. Disconnect power before inspecting a connector."]),
 ("beta.pdf", [
  "Gamma prototype contains 73 test samples. Gamma sensor readings are illustrative only.",
  "Beta sensor calibration interval is exactly 19 minutes. The BETA prototype is distinct from Delta."]),
 ("distractor.pdf", [
  "Calibration survey lists other products. Interval values are not given. Gamma and Delta have different procedures."]),
]

def generate(destination, font_path=None, holdout=False):
    destination=Path(destination); destination.mkdir(exist_ok=False)
    font=fitz.Font("cjk") if font_path is None else fitz.Font(fontfile=str(font_path))
    labels=[]
    for i,(lang,size,gray,angle,truth) in enumerate(HOLDOUT if holdout else SAMPLES,1):
        with fitz.open() as canvas:
            page=canvas.new_page(width=600,height=260)
            name="knownfont"
            page.insert_font(fontname=name,fontbuffer=font.buffer)
            page.insert_text((30,45),truth,fontname=name,fontsize=size,color=(gray,gray,gray),lineheight=1.7)
            if angle: page.set_rotation(angle)
            pix=page.get_pixmap(dpi=240,alpha=False)
            with fitz.open() as scanned:
                dst=scanned.new_page(width=page.rect.width,height=page.rect.height)
                dst.insert_image(dst.rect,pixmap=pix)
                name=f"scan-{i:02}.pdf"
                scanned.save(destination/name)
        labels.append({"path":name,"page":1,"language":lang,"font_size":size,
                       "foreground_gray":gray,"rotation":angle,"expected":truth})
    for name,pages in PDF_TEXT:
        with fitz.open() as doc:
            for line in pages:
                p=doc.new_page(); p.insert_textbox(fitz.Rect(36,36,550,310),line,fontsize=14)
            doc.save(destination/name)
    return labels

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("root");ap.add_argument("labels")
    ap.add_argument("--font",help="Optional installed TrueType font with Hangul support")
    ap.add_argument("--holdout",action="store_true"); a=ap.parse_args(); labels=generate(a.root,a.font,a.holdout)
    with Path(a.labels).open('x',encoding='utf-8') as f: json.dump(labels,f,ensure_ascii=False,indent=2)
