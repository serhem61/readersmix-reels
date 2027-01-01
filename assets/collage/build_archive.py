"""Build a sparse, bilingual subject index from the two pinned NGA CSVs."""
import csv
import json
from pathlib import Path
import re
import sys

REVISION = "fcbbe8c41b1356e1e734369da0a12a8fad0539ab"
SUBJECTS = """
bridge bridges جسر جسور
train trains locomotive قطار قطارات
railroad railway سكك
waterfall waterfalls شلال شلالات
river rivers نهر انهار
canal canals
island islands جزيره جزر
cliff cliffs جرف منحدر
coast coastline ساحل سواحل
watermill watermills ناعوره
landscape landscapes تضاريس
volcano volcanos volcanoes بركان براكين
waterlily lilies زنبق
oak oaks بلوط
pine pines صنوبر
palm palms نخيل نخله
vineyard vineyards كروم
wheat قمح
tulip tulips توليب
lemon lemons ليمون
pear pears كمثري
cherry cherries كرز
sunflower sunflowers
swan swans بجعه بجع
owl owls بومه
monkey monkeys قرد قرود
leopard leopards فهد فهود
wolf wolves ذيب ذياب
fox foxes ثعلب ثعالب
dragon dragons تنين
insect insects حشره حشرات
horseman rider riders فارس فرسان
carriage carriages عربه عربات
windmill windmills طاحونه
factory factories مصنع مصانع
cathedral cathedrals كاتدراييه
monastery monasteries دير
statue statues تمثال تماثيل
museum museums متحف متاحف
school schools مدرسه مدارس
map maps خريطه خرايط
globe globes
glasses spectacles نظارات
armor armour درع دروع
helmet helmets خوذه
coin coins نقود عملات
crown crowns تاج تيجان
ring rings خاتم خواتم
necklace necklaces قلاده
fan fans مروحه
theater theatre مسرح
balcony balconies شرفه
window windows نافذه نوافذ
door doors باب ابواب
gate gates بوابه بوابات
staircase stairs سلالم
kitchen kitchens مطبخ
oven ovens فرن افران
cup cups فنجان اكواب
vessel vessels اناء اواني
bowl bowls وعاء
pot pots
teapot teapots ابريق
sailor sailors بحار
weaver weavers نساج
blacksmith blacksmiths حداد
architect architects معماري
poet poets شاعر شعراء
writer writers كاتب
scientist scientists عالمه علماء
printer printers طباعه
mountain mountains جبل جبال
valley valleys وادي وديان
lake lakes بحيره بحيرات
sea ocean بحر محيط
boat boats قارب قوارب
ship ships سفينه سفن
sailboat sailboats يخت
harbor harbour port ميناء مرفا
lighthouse مناره
beach شاطي شواطي
tree trees شجره اشجار
forest woods غابه غابات
garden gardens حديقه حدايق
flower flowers زهور زهره ازهار
rose roses ورده ورود
fruit fruits فاكهه فواكه
apple apples تفاح تفاحه
grape grapes عنب
bird birds طيور طاير
eagle eagles نسر نسور
duck ducks بط بطه
horse horses حصان خيل خيول
dog dogs كلب كلاب
cow cows cattle بقره ابقار
sheep اغنام خروف
fish fishes اسماك سمكه
lion lions اسد
camel camels بعير ابل
deer غزال غزلان
rabbit rabbits ارنب ارانب
tiger tigers نمر نمور
elephant elephants فيل افيال
butterfly butterflies فراشه فراشات
village villages قريه
church churches كنيسه كنايس
mosque mosques مسجد مساجد
temple temples معبد معابد
castle castles قلعه قلاع
palace palaces قصر قصور
tower towers برج ابراج
fountain fountains نافوره نوافير
pyramid pyramids هرم اهرام
farm farms مزرعه مزارع
barn barns حظيره
street streets شارع شوارع
market markets سوق اسواق
library libraries مكتبه مكتبات
book books كتاب كتب
newspaper newspapers جريده صحيفه
violin كمان
piano بيانو
guitar قيثاره جيتار
musician musicians موسيقيون عازف
painter painters رسام
sculptor sculptors نحات
fisherman fishermen صياد
farmer farmers مزارع فلاح
engine engines محرك محركات
clock clocks
chair chairs كرسي كراسي
table tables طاوله
lamp lamps مصباح مصابيح
vase vases مزهريه
pottery ceramics فخار خزف
basket baskets سله سلال
mirror mirrors مرايا
spoon spoons ملعقه ملاعق
bottle bottles زجاجه زجاجات
shoe shoes حذاء احذيه
hat hats قبعه قبعات
winter شتاء
snow ثلج ثلوج
sunset غروب
storm storms عاصفه عواصف
rain مطر امطار
sky clouds سماء غيوم
desert صحراء
paris باريس
london لندن
rome روما
venice البندقيه
cairo قاهره
egypt مصر
japan يابان
india هند
"""
BLOCK = re.compile(r"bird[’']?s?[- ]eye|nude|naked|bath(?:er|ing)|erotic|death|dead|execution|crucifi|battle|wound|skull|slave|war\b|undress|breast|corpse|killed|decapitat|suicide|bloody|massacre", re.I)


def rows(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def build(folder):
    photos = {r["depictstmsobjectid"]: r["uuid"] for r in rows(folder, "published_images")
              if r["viewtype"] == "primary" and r["openaccess"] == "1"
              and r["iiifurl"] == "https://api.nga.gov/iiif/" + r["uuid"]}
    groups = [line.split() for line in SUBJECTS.strip().splitlines()]
    lookup = {w: group[0] for group in groups for w in group if w.isascii()}
    records = {}
    for r in rows(folder, "objects"):
        uid = photos.get(r["objectid"])
        title, artist = r["title"].strip(), r["attribution"].strip()
        kind = r["classification"]
        if not uid or not artist or not r["endyear"].isdigit() or int(r["endyear"]) >= 1930:
            continue
        if kind not in {"Photograph", "Drawing", "Print", "Painting", "Sculpture", "Decorative Art"}:
            continue
        if len(title) > 110 or BLOCK.search(title):
            continue
        tags = sorted({lookup[w] for w in re.findall("[a-z]+", title.lower()) if w in lookup})
        if tags:
            records[uid] = [title, artist, kind, tags]
    return {"revision": REVISION, "subjects": groups, "records": records}


if __name__ == "__main__":
    data = build(Path(sys.argv[1]))
    Path(__file__).with_name("archive.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(data["records"]), "open-access records")
