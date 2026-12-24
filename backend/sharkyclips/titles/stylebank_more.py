"""The rest of the "My style" bank (1.2.124, see stylebank.py): long-video titles, the hook on the picture, the
question at the end, the sentences of a description and the match story of a long video. Same rules: hand-written,
every line needs proven facts, a name never carries an ending."""

from __future__ import annotations

from .stylebank import BLOCKS, _block


def _long(key: str, rank: int, needs: str, mood: str, lines: str) -> None:
    _block(key, rank, needs, mood, lines, fmt="long")


def _hook(key: str, needs: str, mood: str, lines: str) -> None:
    _block(key, 0, needs, mood, lines, fmt="any", kind="hook")


def _ask(key: str, needs: str, lines: str) -> None:
    _block(key, 0, needs, "talk", lines, fmt="any", kind="question")


def _desc(key: str, needs: str, lines: str) -> None:
    _block(key, 0, needs, "talk", lines, fmt="short", kind="desc")


# ===================================================================== long videos: the whole match in one title

_long("penta_loss", 260, "penta loss", "sad", """
t BEŞ KİŞİYİ TEK TEK GÖMDÜM, MAÇIN SONUNDA GÜLEN YİNE ONLAR OLDU!
t {c} İLE PENTA GELDİ, GALİBİYET YOLDA KAYBOLDU, KAYBETTİK!
t PENTA ATTIĞIM MAÇI NASIL KAYBETTİK, HÂLÂ HESABINI YAPIYORUM!
p {c} İLE BEŞİNİ DE YATIRDIM, MAÇI AYAKTA TUTAMADIK!
p PENTA BENDE KALDI, MAÇ ONLARDA, RÖVANŞ İSTİYORUM!
c PENTA ATTIM, KAYBETTİK, BEN ŞİMDİ KİME NASIL ANLATAYIM?
c {c} İLE PENTA ATIP KAYBETMEK DE BANA NASİP OLDU!
""")

_long("penta_win", 262, "penta win", "penta", """
t PENTA BENDEN, GALİBİYET BİZDEN, BU SEFER KİMSEYE SÖZ DÜŞMEZ!
t {c} İLE BEŞİNİ DE İNDİRDİM, NEXUS DA ARKALARINDAN GİTTİ!
t BEŞ KİŞİ DÜŞTÜ, ARKALARINDAN MAÇ DÜŞTÜ, HEPSİNİ TOPLADIK!
p {c} İLE PENTA ATTIM, ÜSTÜNE BİR DE GALİBİYET KOYDUK!
p BU MAÇTA HER ŞEY VAR: PENTA DA GALİBİYET DE BİZDEN!
c PENTA ATTIM, KAZANDIK, BİR HAFTA YANIMA YAKLAŞMAYIN!
c {c} İLE PENTA VE GALİBİYET, BUGÜN BENDEN İYİSİ YOK!
""")

_long("penta", 200, "penta", "penta", """
t BEŞ KİŞİYİ ARKA ARKAYA DEVİRDİM, PENTA SESİ HÂLÂ KULAĞIMDA!
t {c} İLE DÖRT KİŞİDE DURMADIM, BEŞİNCİYİ DE LİSTEYE YAZDIM!
t MAÇ NORMAL GİDİYORDU, SONRA BİR KAVGADA PENTA GELDİ!
t RAKİP TAKIM KALABALIKTI, PENTADAN SONRA KİMSE KALMADI!
p {c} İLE RAKİP TAKIMI BAŞTAN AŞAĞI SİLDİM, PENTA CEPTE!
p KARŞI TAKIMIN BEŞİ DE AYNI KAVGADA BENDEN GİTTİ, PENTA!
p {c} BU MAÇTA AFFETMEDİ, PENTA İLE İMZAYI ATTI!
c PENTA ATTIM, BU MAÇI TORUNLARIMA BİLE ANLATACAĞIM!
c {c} İLE PENTA GELDİ, YAYINI KAPATIP EMEKLİ OLACAKTIM!
""")

_long("quadra", 190, "quadra", "power", """
t DÖRT KİŞİYİ ALDIM, PENTAYA BİR KİŞİ KALA HAYALİM SUYA DÜŞTÜ!
t {c} İLE QUADRA GELDİ, PENTA KAPIDAN BAKIP GERİ DÖNDÜ!
t DÖRT KİŞİYİ PEŞ PEŞE ALDIM, BEŞİNCİ İÇİN HÂLÂ UYUYAMIYORUM!
p {c} İLE DÖRT KİŞİYİ SİLDİM, KARŞI TARAF DONUP KALDI!
p BİR KAVGADA DÖRT KILL, BU MAÇIN EN SICAK YERİ BURASI!
c QUADRA ALDIM AMA PENTA DİYE BAĞIRDIM, ÇOK UTANDIM!
c {c} İLE QUADRA ATTIM, PENTAMI YİYEN KİŞİYİ ARIYORUM!
""")

_long("triple", 150, "triple", "power", """
t ÜÇ KİŞİ BİRDEN GELDİ, ÜÇÜ DE GRİ EKRANDA SÜRE SAYDI!
t {c} İLE ÜÇ KİŞİYİ İNDİRDİM, MAÇIN RENGİ O AN DEĞİŞTİ!
t TEK BİR KILL YETER DİYORDUM, OYUN ÜÇ TANE BİRDEN VERDİ!
p {c} İLE TRIPLE KILL ALDIM, KORİDORDA İTİRAZ KALMADI!
p ÜÇ KILL AYNI KAVGADAN GELDİ, BU MAÇTA ACIMAK YOK!
c ÜÇ KİŞİYİ ALDIM, MAÇ BOYU BUNU ANLATTIM, HÂLÂ ANLATIYORUM!
c {c} İLE ÜÇ KİŞİ YEDİM, HAZMETMEK MAÇ SONUNA KALDI!
""")

_long("carry_win", 235, "kills_many win", "win", """
t {k} KILL ALDIM, MAÇI SIRTIMDA TAŞIDIM, SONUNDA KAZANDIK!
t {c} İLE {k} KILL ALDIM, KALANINI EKİP HALLETTİ, KAZANDIK!
t BİR MAÇ, {k} KILL, TEK GALİBİYET: KARŞI TAKIM HÂLÂ ŞAŞKIN!
p {c} İLE {k} KILL, BU MAÇIN FATURASI KARŞI TAKIMA!
p {k} KILL İLE ORTALIĞI TOPLADIM, MAÇI DA PAKET YAPTIK!
c {k} KILL ALDIM, KAZANDIK, BELİM İÇİN FİZİK TEDAVİ LAZIM!
c {c} İLE {k} KILL ALDIM, KİM TAŞIDI DİYE SORAN OLMASIN!
""")

_long("carry_loss", 236, "kills_many loss", "sad", """
t {k} KILL ALDIM, YETMEDİ, MAÇI YİNE ONLAR ALIP GİTTİ!
t {c} İLE {k} KILL ALDIM, TABELADA YİNE BOZGUN YAZIYOR!
t BU KADAR KILL İLE KAYBEDİLİR Mİ? {k} KILL ALDIM, KAYBETTİK!
p {c} İLE {k} KILL, BEN DOYDUM, MAÇ AÇ KALDI, KAYBETTİK!
p {k} KILL BENDE, GALİBİYET ONLARDA, HESAP KAPANMADI!
c {k} KILL ALDIM, KAYBETTİK, ŞİKÂYET KUTUSU NEREDE?
c {c} İLE {k} KILL ALIP KAYBETTİM, BU DA BENİM YETENEĞİM!
""")

_long("feed_win", 230, "deaths_many win", "win", """
t {d} KERE ÖLDÜM, MAÇI YİNE DE KAZANDIK, SAKIN SORMAYIN!
t {c} İLE {d} KEZ ÖLDÜM, SONUNDA ZAFER EKRANINA BAKTIM!
t GRİ EKRANDA YAŞADIM, ZAFER EKRANINDA UYANDIM: {d} ÖLÜM!
p {d} KERE DÜŞTÜM, {d} KERE KALKTIM, SONUNDA MAÇI ALDIK!
p {c} {d} KEZ DÜŞTÜ, TAKIM BİR KEZ BİLE PES ETMEDİ!
c {d} ÖLÜM, BİR GALİBİYET: TAKTİK Mİ ŞANS MI KARIŞTIRMAYIN!
c {c} İLE {d} KERE ÖLDÜM, KAZANINCA KİMSE HATIRLAMADI!
""")

_long("feed_loss", 228, "deaths_many loss", "sad", """
t {d} KERE ÖLDÜM, HER SEFERİNDE BU SON DEDİM, KAYBETTİK!
t {c} İLE {d} KEZ ÖLDÜM, MAÇ DA BENİMLE BİRLİKTE GİTTİ!
p {d} KERE DÜŞTÜM, KAÇTIĞIMI GÖREN OLMADI, KAYBETTİK!
c {d} ÖLÜM, SIFIR PİŞMANLIK, BİRAZ PİŞMANLIK, KAYBETTİK!
c {c} İLE GRİ EKRANA TAŞINDIM: {d} ÖLÜM, BİR BOZGUN!
""")

_long("nemesis", 215, "nemesis", "death", """
t {e} BENİ {en} KERE ÖLDÜRDÜ, ARTIK AKRABA SAYILIRIZ!
t NEREYE GİTSEM {e} ORADAYDI, TAM {en} KERE ALDI BENİ!
t {c} İLE OYNADIM, {e} BENİ {en} KERE BULDU, İNATLAŞTIK!
p {e} {en} KERE ALDI BENİ, YİNE DE OYUNU BIRAKMADIM!
c {e} BENİ TAM {en} KERE GÖMDÜ, MEZARIMIN TAPUSU ONDA!
c {c} İLE MAÇ BOYU {e} KÂBUSU: {en} RANDEVU, {en} MEZAR!
""")

_long("comeback", 250, "comeback win", "win", """
t ÜMİDİ KESTİĞİMİZ MAÇI GERİDEN GELİP ÇEVİRDİK, BİZ DE ŞAŞTIK!
t {c} İLE GERİDEN GELDİK, ERKEN SEVİNENLERİ SUSTURDUK!
t TABELA BİZE GÜLÜYORDU, SONUNDA BİZ TABELAYA GÜLDÜK!
p FARKI KAPATTIK, ÖNE GEÇTİK, MAÇI ELLERİNDEN ALDIK!
p {c} İLE BATAN GEMİYİ LİMANA ÇEKTİK, MAÇ BİZİM!
c GERİDEYDİK, HERKES SUÇLU ARIYORDU, SONRA KAZANDIK!
c {c} İLE GERİDEN GELDİK, FF YAZAN ELLER UTANSIN!
""")

_long("steal_win", 255, "steal win", "steal", """
t BARON İÇİN TERLEYEN ONLARDI, ALAN BİZDİK, KAZANAN DA BİZ OLDUK! | +baron_steal
t EJDERİ KESEN ONLARDI, ALAN BİZDİK, MAÇIN SONU DA AYNI OLDU! | +dragon_steal
t {c} İLE SON VURUŞU KAPTIK, KARŞI TAKIM MAÇTAN SOĞUDU!
p ELLERİNDEKİNİ ALDIK, ARDINDAN MAÇI DA CEBE İNDİRDİK!
c ÖNCE GANİMETİ ÇALDIK, SONRA MAÇI, SABIKA KAYDIMIZ KABARIK!
c {c} İLE HIRSIZLIK YAPTIK, ÜSTÜNE KAZANDIK, KİMSE DUYMASIN!
""")

_long("steal", 185, "steal", "steal", """
t ONLAR UĞRAŞTI, SON VURUŞ BİZDEN GELDİ, GANİMET BİZE KALDI!
t {c} İLE KARŞI TAKIMIN PLANINI BOZDUK, GANİMET BİZDE!
p GÖZLERİNİN ÖNÜNDE ALDIK, ARKAMIZDAN BAKMAKLA KALDILAR!
c HIRSIZLIK DİYENLER OLDU, BİZ BUNA ZAMANLAMA DİYORUZ!
""")

_long("ace_win", 205, "ace win", "win", """
t BEŞİ BİRDEN DÜŞTÜ, MAÇIN KADERİ O KAVGADA YAZILDI!
t {c} İLE KAVGAYI KAZANDIK, ARDINDAN MAÇ DA BİZE GELDİ!
t KARŞI TAKIMI KOMPLE YATIRDIK, NEXUS SAHİPSİZ KALDI!
p ACE ATTIK, MAÇI DA KAZANDIK, BUGÜN KEYFİMİZE DİYECEK YOK!
p {c} VE EKİP BUGÜN KİMSEYE NEFES ALDIRMADI, KAZANDIK! | -deaths_many -nemesis
c ACE ATTIK, KAZANDIK, HERKES EN İYİSİ BENDİM DİYOR!
c {c} İLE KAVGAYI ALDIK, KİM NE YAPTI HÂLÂ TARTIŞIYORUZ!
""")

_long("ace_loss", 206, "ace loss", "sad", """
t BEŞİNİ BİRDEN YATIRDIK, MAÇI YİNE DE ELİMİZDEN KAÇIRDIK!
t {c} İLE KAVGAYI KAZANDIK, SAVAŞI KAYBETTİK, OLMADI!
p ACE BİZİM, MAÇ ONLARIN, BU HESAP BURADA BİTMEZ!
c ACE ATTIK, KAYBETTİK, NASIL BAŞARDIK BİZ DE BİLMİYORUZ!
c {c} İLE ACE GÖRDÜM, BOZGUN GÖRDÜM, HEPSİ AYNI MAÇTA!
""")

_long("baron_win", 180, "baron win", "win", """
t BARONU ALDIK, GÜCÜNÜ BOŞA HARCAMADIK, MAÇ BİZE KALDI!
t {c} İLE MORLARI GİYDİK, KALAN YOLU KOŞARAK BİTİRDİK, KAZANDIK!
p MOR GÜCÜ ALDIK, NEXUS'A KADAR FRENE HİÇ BASMADIK!
c BARONU ALANA MAÇ HEDİYEYMİŞ, KAMPANYAYI KAÇIRMADIK!
""")

_long("fb_win", 170, "first_blood win", "win", """
t MAÇIN KAPISINI İLK KANLA AÇTIM, EKİP ZAFERLE KAPATTI!
t {c} İLE İLK KANI YAZDIRDIM, GERİSİ TIKIR TIKIR GELDİ, KAZANDIK!
p İLK KANLA GAZA GELDİK, NEXUS PATLAYANA KADAR HIZ KESMEDİK!
c {c} İLE İLK KAN BENİM, GALİBİYET BİZİM, HAVASI BİR HAFTA YETER!
""")

_long("fb_loss", 172, "first_blood loss", "sad", """
t İLK KAN GELİNCE MAÇ BİZİM SANDIM, SONUNDA KAYBEDEN BİZDİK!
t {c} İLE FIRTINA GİBİ BAŞLADIK, SONUNDA BİZ ISLANDIK!
p İLK DARBE BENDEN, SON DARBE ONLARDAN, KAYBETTİK!
c İLK KANDA VİDEOYU KESSEYDİM KAZANDIK SANACAKTINIZ!
""")

_long("argue_win", 178, "argue win", "win", """
t BİRBİRİMİZE BAĞIRA BAĞIRA MAÇI KAZANDIK, BU NASIL TAKIM?
t {c} İLE HEM TAKIMLA KAPIŞTIM HEM MAÇI KAZANDIK!
p TARTIŞTIK, KÜSTÜK, BARIŞTIK, ARADA MAÇI DA KAZANDIK!
c SES KANALINDA SAVAŞ, HARİTADA ZAFER: BU EKİP NORMAL DEĞİL!
c {c} İLE TAKIMA HAKEMLİK YAPARKEN MAÇI DA KAZANDIK!
""")

_long("argue_loss", 179, "argue loss", "rage", """
t RAKİPLE DEĞİL BİRBİRİMİZLE OYNADIK, KAYBEDEN BİZ OLDUK!
t {c} İLE TAKIMA LAF YETİŞTİRİRKEN MAÇI KAÇIRDIK, KAYBETTİK!
c SUÇLU BULUNDU MU? HAYIR! MAÇ KAYBEDİLDİ Mİ? EVET!
p SÖZÜMÜ SÖYLEDİM, MAÇI KAYBETTİK, PİŞMAN DEĞİLİM!
""")

_long("laugh_win", 176, "laugh win", "comic", """
t GÜLMEKTEN OYNAYAMADIK SANDIK, MEĞER KAZANIYORMUŞUZ!
t {c} İLE GÜLMEKTEN KAZANDIĞIMIZI SONRADAN FARK ETTİK!
p KAHKAHA BİZDEN, GALİBİYET BİZDEN, BU EKİBİ KİMSE BOZMASIN!
c MAÇI KAZANDIK AMA AKILDA KALAN YİNE GEYİKLER OLDU!
c {c} İLE KAZANDIM, KARNIM HÂLÂ GÜLMEKTEN AĞRIYOR!
""")

_long("laugh_loss", 177, "laugh loss", "comic", """
t MAÇI KAYBETTİK, GÜLMEKTEN ÜZÜLMEYE SIRA GELMEDİ!
t {c} İLE KAYBETTİK AMA BU KADAR GÜLDÜĞÜMÜZ MAÇ AZDIR!
c SKOR KÖTÜ, GEYİK EFSANE, KAYBETTİK AMA KİMSE KALKMADI!
p KAYBETTİK, NEŞEYİ KAPTIRMADIK, SIRADAKİ MAÇA HAZIRIZ!
""")

_long("win", 110, "win", "win", """
t {c} İLE UĞRAŞTIM, DİDİNDİM, SONUNDA KAZANDIK, OH BE!
t RAHAT MAÇ OLUR DEDİK, TERLEYE TERLEYE KAZANDIK!
p {c} OYNADIM, EKİP DAĞITTI, GALİBİYETİ PAYLAŞTIK!
p BAŞLADIK, SAVAŞTIK, NEXUS'U DEVİRDİK, MAÇ BİZİM!
c KAZANDIK, BEN TAŞIDIM DİYENLERİN SIRASI KAPIDAN TAŞTI!
c {c} İLE KAZANDIK, SES KANALINDA HERKES KAHRAMAN!
""")

_long("loss", 112, "loss", "sad", """
t {c} İLE HER YOLU DENEDİM, MAÇ BİR TÜRLÜ BİZE GELMEDİ!
t KAZANDIK DİYECEKTİK, OYUN CÜMLEMİZİ YARIDA KESTİ!
p KAYBETTİK AMA KOLAY LOKMA OLMADIK, BUNU DA YAZIN BİR YERE!
c {c} İLE KAYBETTİK, SUÇLU LİSTESİ İKİ SAYFA SÜRDÜ!
c KAYBETTİK, BİR MAÇ DAHA DEDİK, İŞTE BÖYLE BAŞLIYOR!
""")

_long("first_blood", 100, "first_blood", "power", """
t DAHA İLK DAKİKALARDA İLK KANI KAPTIM, KEYFİM ORADAN GELİYOR!
t {c} İLE İLK KANI ERKEN ALDIM, KARŞI TARAF GÖZÜNÜ AÇAMADI!
c İLK KAN BENDEN GELDİ, EKİBE HER DAKİKA BUNU HATIRLATTIM!
""")

_long("shutdown", 105, "shutdown", "gold", """
t SERİ YAPAN RAKİP KARŞIMA ÇIKTI, ÖDÜLÜNÜ BANA BIRAKTI!
t {c} İLE ÖDÜLLÜ ADAMI DÜŞÜRDÜM, ALTINLAR BİZE AKTI!
c SHUTDOWN ALDIM, BİR ANDA ZENGİN OLDUM, SELAMI KESTİM!
""")

_long("argue", 90, "argue", "rage", """
t RAKİBİ UNUTTUK, MAÇIN YARISINDA BİRBİRİMİZLE KAPIŞTIK!
t {c} İLE OYNADIM, BİR YANDAN TAKIMLA HESAPLAŞTIM!
c BU MAÇIN YARISI OYUN, YARISI AİLE İÇİ TARTIŞMA!
""")

_long("laugh", 92, "laugh", "comic", """
t CİDDİ BİR MAÇ OYNAYACAKTIK, GÜLMEKTEN YARISI GİTTİ!
t {c} İLE OYNAMAYA GELDİM, GÜLMEKTEN OYNAYAMADIM!
c SKORU UNUTTUM, SES KANALINDAKİ KAHKAHAYI UNUTMADIM!
""")

_long("death", 70, "death", "death", """
t PLANLAR YAPTIM, HEPSİ GRİ EKRANDA BİTTİ, YİNE DE GİRDİM! | +lol
t {c} İLE CESUR OYNADIM, CESARETİN BEDELİ MEZAR OLDU!
c ÖLDÜM, KALKTIM, YİNE ÖLDÜM, BİR SÜRE SONRA ALIŞTIM! | +deaths_two
""")

_long("general", 1, "", "talk", """
t {c} İLE MAÇA GİRDİM, KAYDI DURDURMAYA KIYAMADIM, BUYURUN!
t BİR MAÇ OYNADIK, BOŞ YERLERİNİ ATTIM, GERİSİ SİZE KALDI!
p {c} İLE BİR MAÇ: BEKLEMEK YOK, UZATMAK YOK, SADECE OYUN!
c MAÇIN SIKICI YERLERİNİ ATTIM, GERİYE BİZİM HALİMİZ KALDI!
c {c} İLE OYNADIĞIM MAÇI İZLERKEN KENDİME LAF SÖYLEDİM!
t KAYIT AÇIKMIŞ, NE KONUŞTUYSAK HEPSİ BU VİDEODA ORTAYA ÇIKTI!
""")

# ===================================================================== the hook on the picture (3-5 words)

_hook("penta", "penta", "penta", """
BEŞİ DE BENDEN GİTTİ
PENTA GELDİ, TUTMAYIN BENİ
BEŞ KİŞİ, SIFIR KURTULAN
{c} İLE BEŞTE BEŞ
""")
_hook("penta_loss", "penta loss", "sad", """
PENTA VAR, GALİBİYET YOK
BEŞ KILL YİNE YETMEDİ
""")
_hook("quadra", "quadra", "power", """
DÖRT KİŞİ GİTTİ, BİRİ KALDI | -ace
PENTAYA BİR ADIM KALDI
DÖRT KİŞİYİ PEŞ PEŞE ALDIM
{c} DÖRT KİŞİYİ SİLDİ
""")
_hook("triple", "triple", "power", """
ÜÇÜ DE GERİ DÖNEMEDİ
ÜÇ KİŞİ, TEK KAVGA
ÜÇ KİŞİYİ BİRDEN YEDİM
{c} İLE ÜÇTE ÜÇ
""")
_hook("double", "double", "power", """
İKİSİ BİRDEN GİTTİ
BİR KAVGA, İKİ KILL
YANINDAKİNİ DE ALDIM
{c} İLE ÇİFTE KILL
""")
_hook("solo", "solo", "power", """
BİRE BİR, TEK ÇIKAN BEN
YARDIMSIZ ALDIM GİTTİ
TEKE TEK İSTEDİ, ALDI
{c} BİRE BİR AFFETMEZ
""")
_hook("ace", "ace", "power", """
KARŞIDA KİMSE KALMADI
BEŞİ BİRDEN YERDE
RAKİP TAKIM KOMPLE GİTTİ
ACE ATTIK, MEYDAN BİZİM
{c} İLE ACE GÖRDÜK
""")
_hook("ace_win", "ace win_now", "win", """
SON KAVGA, SONRA ZAFER
ACE GELDİ, MAÇ BİTTİ
RAKİP YOK, NEXUS PATLADI
""")
_hook("ace_baron", "ace ace_then_baron", "power", """
ÖNCE ACE, SONRA BARON
RAKİP YOK, BARON BİZİM
""")
_hook("shutdown", "shutdown", "gold", """
ÖDÜL ARTIK BENİM CEBİMDE
SERİSİNİ BEN BİTİRDİM
ALTIN AYAĞIMA KADAR GELDİ
""")
_hook("first_blood", "first_blood", "power", """
MAÇIN İLK KANI BENDEN
SİFTAH BENDEN, GERİSİ BİZDEN
MAÇIN KAPISINI BEN AÇTIM
{c} İLE İLK KAN
""")
_hook("baron", "baron", "power", """
BARON BİZDE, KULELER KORKSUN
KOCA BARONU DEVİRDİK
MOR GÜÇ ARTIK BİZDE
""")
_hook("dragon", "dragon", "dragon", """
EJDER BİZİM ÇANTADA
EJDERİ EVE GÖTÜRÜYORUZ
EJDER GELDİ, BİZDE KALDI
""")
_hook("baron_steal", "baron_steal", "steal", """
BARONU ELLERİNDEN ALDIK
ONLAR KESTİ, BİZ ALDIK
BARON HIRSIZI GELDİ
""")
_hook("dragon_steal", "dragon_steal", "steal", """
EJDERİ ELLERİNDEN KAPTIK
EJDER SAHİP DEĞİŞTİRDİ
KESEN ONLAR, ALAN BİZ
""")
_hook("comeback", "comeback win", "win", """
GERİDEYDİK, SONRA DÖNDÜK
BİTTİ DEDİKLERİ MAÇI ALDIK
""")
_hook("win", "win_now", "win", """
ZAFER EKRANI BİZİM
NEXUS DÜŞTÜ, MAÇ BİZİM
KAZANDIK, SES KANALI YIKILDI
""")
_hook("loss", "loss_now", "sad", """
KAYBETTİK, SUÇLU ARANIYOR
MAÇ GİTTİ, LAF KALDI
""")
_hook("tower", "tower", "tower", """
KULE ALTINDA KAVGA VAR
KULE BİLE DURDURAMADI | +kill -death
KULE HESABI BANA KESTİ | +death
""")
_hook("tower_shot", "cue_tower_shot", "tower", """
KULE YİNE BENİ SEÇTİ
KULENİN DERDİ BENİMLE
""")
_hook("kill_death", "kill kills_then_death", "death", """
ALDIM, SONRA BENİ ALDILAR
BİR KILL, BİR MEZAR
GİDERKEN BİRİNİ GÖTÜRDÜM
""")
_hook("multi_death", "multi kills_then_death", "death", """
TOPLADIM, SONRA TOPLANDIM
BİR TANE DAHA DERKEN ÖLDÜM
ŞOV GÜZELDİ, SONU KÖTÜ
""")
_hook("died_took", "death took_after", "power", """
BEN ÖLDÜM, EKİP ALDI
ÖLÜMÜM BOŞA GİTMEDİ
""")
_hook("death", "death", "death", """
BİR ADIM FAZLA ATTIM
AV BEN OLDUM
KAÇARIM SANDIM, KAÇAMADIM
{e} BENİ YİNE BULDU | +nemesis_again
CESARET VAR, CAN YOK
YERDE YATAN BENİM
""")
_hook("escape", "escape", "run", """
ÖLDÜM SANDINIZ, ÖLMEDİM
AZRAİL KAPIDAN DÖNDÜ
KIL PAYI KURTULDUM
""")
_hook("ally_multi", "ally_multi", "power", """
{a} HEPSİNİ TOPLADI
BANA KILL KALMADI
{a} BUGÜN DURMUYOR
""")
_hook("enemy_multi", "enemy_multi", "sad", """
ADAMI BİZ BESLEDİK
{x} BİZİ SIRAYLA ALDI
""")
_hook("enemy_ace", "ace_enemy", "sad", """
BEŞİMİZ DE YERDEYİZ
KAVGAYA GİRDİK, ÇIKAMADIK
""")
_hook("baron_lost", "baron_enemy", "sad", """
BARON DA ELDEN GİTTİ
BARONA GEÇ KALDIK
""")
_hook("kill", "kill", "power", """
BİR KİŞİ EKSİLDİNİZ BEYLER
BU KILL TAM BANA GÖRE
BİRİ DAHA LİSTEDEN SİLİNDİ
""")
_hook("fight", "fight", "power", """
ORTALIK BİR ANDA KARIŞTI
HERKES BİRBİRİNE GİRDİ
KİM KİME VURUYOR BELİRSİZ
""")
_hook("no_ulti", "cue_no_ulti", "comic", """
ULTİM VAR SANIYORDUM
ULTİ YOKMUŞ, BEN VARDIM
""")
_hook("sorry", "cue_sorry", "comic", """
HATA BENDE, PARDON KANKA
PARDON DEDİM, GEÇ KALDIM
""")
_hook("mute", "cue_mute", "comic", """
MUTE ATTIM, HUZUR GELDİ
SUSTURDUM, MAÇ GÜZELLEŞTİ
""")
_hook("sold", "cue_sold", "rage", """
TAKIM BENİ SATTI
SATILDIK, HABERİMİZ YOK
""")
_hook("swarm", "cue_swarm", "shock", """
BUNLAR KAÇ KİŞİ YA
HEPSİ BİRDEN BANA GELDİ
""")
_hook("how_died", "cue_how_died", "death", """
BEN NASIL ÖLDÜM ŞİMDİ
NE OLDUĞUNU GÖRMEDİM BİLE
""")
_hook("dodge", "cue_dodge", "run", """
YETENEK GELDİ, BEN YOKTUM
KIL PAYI YANA KAYDIM
""")
_hook("ulti_hit", "cue_ulti_hit", "power", """
BU ULTİYE İYİ BAKIN
ULTİ TAM YERİNE GİTTİ
""")
_hook("fear_steal", "cue_fear_steal", "shock", """
ÇALACAKLAR DİYE KORKTUM
""")
_hook("no_no", "cue_no_no", "shock", """
HAYIR DEDİM, DİNLEMEDİ
YAPMA DEDİM, OLDU BİTTİ
""")
_hook("ff", "cue_ff", "comic", """
FF DEDİK, DEVAM ETTİK
""")
_hook("bug", "cue_bug", "shock", """
OYUN MU BOZUK, BEN Mİ | @comic
BU OYUNDA BİR İŞ VAR
""")
_hook("said_kill", "cue_said_kill", "power", """
SONUNDA BİR KILL GELDİ
""")
_hook("laugh", "laugh", "comic", """
GÜLMEKTEN OYUN OYNAYAMIYORUZ
CİDDİ OYNAYACAKTIK, OLMADI
KAHKAHA OYUNU GEÇTİ
OYUN DURSUN, GÜLÜYORUZ
""")
_hook("argue", "argue", "rage", """
RAKİP DEĞİL, BİZİM TAKIM
KAVGA SES KANALINDA
TAKIMA BİR ÇİFT LAFIM VAR
SABRIM BURADA BİTTİ
""")
_hook("surprise", "surprise", "shock", """
GÖZÜME BEN DE İNANMADIM
BU GERÇEKTEN OLDU MU
AĞZIM AÇIK KALDI
NE GÖRDÜM BEN ŞİMDİ
BEYNİM BİR DURDU
BUNU HİÇ BEKLEMİYORDUM
""")
_hook("scream", "scream", "shock", """
SESİ KISIN, BAĞIRIYORUM
EVİ BEN İNLETTİM
SAKİN KALAMADIM, OLMADI
""")
_hook("talk", "talk", "talk", """
OYUN BAHANE, SOHBET ŞAHANE
KONU YİNE DAĞILDI
MUHABBET MAÇI GEÇTİ
KAYIT AÇIKMIŞ, YANDIK
SUSMAYI YİNE BECEREMEDİK
BU EKİP HİÇ SUSMAZ
MAÇ BEKLESİN, KONUŞUYORUZ
LAFIN SONU GELMİYOR
ÇENEMİZ OYUNDAN HIZLI
""")
_hook("clutch", "clutch shooter", "power", """
TEK KALDIM, YETTİ | -death
SON KİŞİ BENİM
""")
_hook("fps_multi", "fps_multi shooter", "aim", """
GELEN GİTTİ, SIRADAKİ GELSİN
ŞARJÖR HÂLÂ SICAK
""")
_hook("headshot", "headshot shooter", "aim", """
KASKA GÜVENDİ, OLMADI
KAFADAN GİTTİ, KASK KALDI
""")
_hook("defense", "defense shooter", "guard", """
BU KAPIDAN GEÇİŞ YOK
""")
_hook("extract", "extract shooter", "run", """
ÇANTA DOLU, BEN ÇIKTIM
""")
_hook("extract_fail", "extract_fail shooter", "sad", """
ÇANTA DOLDU, BEN ÇIKAMADIM
""")
_hook("general", "", "talk", """
BU SAHNEYİ KESEMEDİM
BURAYI İYİ İZLEYİN
BU KLİP BENDE KALMASIN
ARŞİVDEN BİR SAHNE ÇIKTI
BUNU SİLMEYE KIYAMADIM
""")

# ===================================================================== the question at the end (at most 60 characters)

_ask("penta", "penta", """
Senin son pentan hangi şampiyonlaydı?
Penta atınca ilk kime haber verirsin?
Beşinciyi ekibe bırakır mıydın?
Penta mı daha zor, sonrasında susmak mı?
""")
_ask("penta_loss", "penta loss", """
Penta atıp kaybettiğin maç oldu mu?
Sence bu maçın suçlusu kim?
Penta mı galibiyet mi, birini seçsen?
""")
_ask("quadra", "quadra", """
Beşinci kaçınca sen de sinirlenir misin?
Sence bu quadra pentaya döner miydi?
Quadra attın, beşinciyi kovalar mıydın?
Pentayı kaçırdığın o anı hatırlıyor musun?
""")
_ask("triple", "triple", """
Üç kişiyi görünce girer misin, kaçar mısın?
Dördüncü için devam eder miydin?
Sence bu triple kill kimin hatası?
Bu üç kişiden hangisi en çok üzüldü?
""")
_ask("double", "double", """
İkisini de alır mıydın, biri yeter miydi?
Sence hangisi önce düşmeliydi?
Bu kavgaya ikiye karşı girer miydin?
İkinciyi kovalamak mantıklı mıydı?
""")
_ask("solo", "solo", """
Bire birde en çok kime güveniyorsun?
Bu düelloya sen girer miydin?
Bire bir kaybetmek mi zor, kabul etmek mi?
""")
_ask("ace_win", "ace win_now", """
Bu ace olmasa maç döner miydi?
Son kavgada en iyi kim oynadı?
Sence maçı ace mi bitirdi, rakibin hatası mı?
""")
_ask("ace", "ace", """
Bu ace sonrası ilk nereye koşardın?
Bu kavgayı sence kim başlattı?
Ace sonrası baron mu, kule mi?
Bu kavganın yıldızı kimdi?
""")
_ask("ace_baron", "ace_then_baron", """
Beşi de ölünce önce nereye gidersin?
Rakip yokken barona girer miydin?
""")
_ask("shutdown", "shutdown", """
Ödüllü rakibi görünce sen de gider misin?
Bu altınla ilk hangi eşyayı alırdın?
Sence bu ödül kime yakışırdı?
""")
_ask("first_blood", "first_blood", """
İlk kan mı daha tatlı, son kule mi?
Maça ilk kanla başlayınca rahatlar mısın?
Sence ilk kan maçı belirler mi?
""")
_ask("first_blood_loss", "first_blood loss", """
Bu kadar iyi başlayıp nasıl kaybettik?
Maçı bizden alan hata hangisiydi?
""")
_ask("baron", "baron", """
Baron için bu riske girer miydin?
Baron sonrası ilk hangi koridoru iterdin?
Sence baron mu, kule mi daha değerli?
""")
_ask("dragon", "dragon", """
Bu ejderi savaşmadan bırakır mıydın?
Ejder mi, kule mi: sen hangisi?
Sence ejderi kim daha çok hak etti?
""")
_ask("steal", "steal", """
Çalmak mı daha keyifli, savaşıp almak mı?
En son neyi rakibin elinden kaptın?
Bu hırsızlığın cezası ne olmalı?
""")
_ask("comeback", "comeback win", """
Geriden gelirken moralini ne ayakta tutar?
En geriden döndüğün maç hangisiydi?
Sence maçı ne döndürdü?
""")
_ask("win", "win_now", """
Bu maçı sence kim taşıdı?
Kazanınca bir maç daha der misin?
Son kavgada sen nereye giderdin?
""")
_ask("loss", "loss_now", """
Bu maç sence nerede kaçtı?
Suçu kime yazıyoruz?
Yenildikten sonra oyunu kapatabiliyor musun?
""")
_ask("tower_shot", "cue_tower_shot", """
Kule sana da böyle takar mı?
Kule haklı mıydı, ben mi?
""")
_ask("tower", "tower", """
Kule altına bu şekilde girer miydin?
Kuleden korkar mısın, dalar mısın?
""")
_ask("multi_death", "multi kills_then_death", """
Bir tane daha kovalar mıydın, döner miydin?
Bu kadar kill bir ölüme değer mi?
Açgözlülük mü, cesaret mi?
""")
_ask("kill_death", "kill kills_then_death", """
Bu takas sence kârlı mı?
Kill alıp ölmek mi, yaşayıp kaçmak mı?
Giderken birini götürmek sayılır mı?
Kill sonrası dönmek mi, devam mı?
""")
_ask("died_took", "death took_after", """
Benim ölümüm boşa mı gitti, değdi mi?
Yem olmak da takım oyunu sayılır mı?
""")
_ask("death", "death", """
Senin planın kaçmak mı olurdu, vurmak mı?
Bu ölüm kimin suçu: benim mi, takımın mı?
Sence nerede geri dönmeliydim?
Bu ölüme kaç dakika üzülürsün?
{e} karşına çıksa sen ne yapardın? | +killer
Cesaret mi bu, acemilik mi?
En saçma ölümün nasıl olmuştu?
""")
_ask("escape", "escape", """
Buradan kurtulur muydun?
Kaçarken dönüp vurur musun?
""")
_ask("ally_multi", "ally_multi", """
Sence bu kavgayı {a} tek başına mı aldı?
Takımda böyle bir {a} ister misin?
Arkadaşın toplarken sen ne yaparsın?
""")
_ask("enemy_multi", "enemy_multi", """
{x} için sen nasıl önlem alırdın?
Rakip şişince ff mi, inat mı?
""")
_ask("enemy_ace", "ace_enemy", """
Bu kavgaya hiç girmemeli miydik?
Beşimiz ölünce suç kimde olur?
""")
_ask("baron_lost", "baron_enemy", """
Baronu bırakmak mı doğruydu, savaşmak mı?
Baron gidince maç da gider mi?
""")
_ask("kill", "kill", """
Bu kill temiz miydi, şanslı mıydı?
Bu fırsatı sen de böyle kullanır mıydın?
Rakip burada ne yapmalıydı?
Sence rakip nerede hata yaptı?
""")
_ask("fight", "fight", """
Bu kavgada önce kime vururdun?
Kavgaya girer miydin, izler miydin?
Bu karışıklıkta ilk hedefin kim olurdu?
""")
_ask("no_ulti", "cue_no_ulti", """
Ultin var sanıp daldığın oldu mu?
Ultisiz girmek cesaret mi, hata mı?
""")
_ask("sorry", "cue_sorry", """
Bu pardonu kabul eder miydin?
Takımda en çok pardon diyen kim?
""")
_ask("mute", "cue_mute", """
Sen kaçıncı dakikada mute atarsın?
Mute atmak ayıp mı, ilaç mı?
""")
_ask("sold", "cue_sold", """
Seni en çok satan arkadaşın kim?
Bu satış affedilir mi?
""")
_ask("swarm", "cue_swarm", """
Bu kalabalığı görünce kaçar mıydın?
Hepsi sana gelse ilk ne yapardın?
""")
_ask("how_died", "cue_how_died", """
Ben nasıl öldüm, gören var mı?
Beni kim öldürdü, sen gördün mü?
""")
_ask("ff", "cue_ff", """
Sen burada ff'e basar mıydın?
Takımda ilk ff diyen kim olur?
""")
_ask("dodge", "cue_dodge", """
Bu kadar refleks normal mi?
Sen bundan kaçabilir miydin?
""")
_ask("ulti_hit", "cue_ulti_hit", """
Bu ultiye on üzerinden kaç?
Bu ultiyi daha erken atar mıydın?
""")
_ask("fear_steal", "cue_fear_steal", """
Senden en son ne çaldılar?
Smite sana emanet olsa korkar mısın?
""")
_ask("no_no", "cue_no_no", """
Senin en uzun hayır dediğin an hangisi?
Bu anda sen ne diye bağırırdın?
""")
_ask("bug", "cue_bug", """
Oyun mu suçlu, ben mi?
Başına gelen en garip hata neydi?
""")
_ask("teleport", "cue_teleport", """
Teleport atan rakibe kızar mısın?
Işınlanıp gelene ne yapardın?
""")
_ask("said_kill", "cue_said_kill", """
Tek bir kill moralini düzeltir mi?
Kötü giderken seni ne toparlar?
""")
_ask("argue", "argue", """
Bu tartışmada kim haklı?
Takımla kavga mı, sessizce oyun mu?
Bu lafa ne cevap verirdin?
Takım arkadaşına en son neye kızdın?
Haklı olan ben miyim, takım mı?
""")
_ask("laugh", "laugh", """
Sizin ekipte en çok kim güldürüyor?
Gülmekten oyunu berbat ettiğin oldu mu?
Buna sen de güler miydin?
Ciddi oynayan bir ekibin var mı?
""")
_ask("surprise", "surprise", """
Bunu gören sadece ben miyim?
Bunu görünce ilk sözün ne olurdu?
Böylesini daha önce gördün mü?
Bu sahneyi kaç kere geri sardın?
""")
_ask("scream", "scream", """
Oyunda en son neye bağırdın?
Komşun bu sese ne derdi?
Sen de oynarken bağırır mısın?
Kulaklığın sağlam kaldı mı?
""")
_ask("talk", "talk", """
Maçta en çok kim konuşur sizde?
Oynarken sohbet mi, sessizlik mi?
Bu muhabbete sen ne eklerdin?
Oyun mu önemli, muhabbet mi?
Sizin ekip de böyle konuşur mu?
Maçta susabilen bir takım var mı?
Bu sohbete sen de dalar mıydın?
Ekipte konuyu ilk kim dağıtır?
Sizde oyun sesi mi baskın, muhabbet mi?
""")
_ask("clutch", "clutch shooter", """
Tek kalınca elin titrer mi?
Bu durumda saklanır mıydın?
""")
_ask("fps_multi", "fps_multi shooter", """
Bu açıda kaç kişi beklerdin?
Şarjör bitse kaçar mıydın?
""")
_ask("headshot", "headshot shooter", """
En son kimi kafadan aldın?
Kafaya mı nişan alırsın, gövdeye mi?
""")
_ask("defense", "defense shooter", """
Bu noktayı tek başına tutar mıydın?
Burada kalır mıydın, çekilir miydin?
""")
_ask("extract", "extract shooter", """
Çanta dolunca hemen çıkar mısın?
Bir ganimet daha alır mıydın?
""")
_ask("extract_fail", "extract_fail shooter", """
En çok hangi ganimete yandın?
Buradan çıkış var mıydı sence?
""")

# ===================================================================== a Short's description (1-2 sentences)

_desc("penta_loss", "penta loss", """
{c} ile beş kişiyi arka arkaya indirip pentayı aldım. Maçın sonunda kaybeden taraf yine biz olduk!
Pentayı aldım, sevindim, sonra maçı kaybettik. Bu nasıl hesap, ben de çözemedim!
""")
_desc("penta", "penta", """
{c} ile girdiğim kavgadan pentayla çıktım. Karşı takımın beşi de aynı listeye yazıldı!
Dört kill yeterdi ama durmadım, beşinciyi de aldım. Penta sesini duyunca elim ayağıma dolaştı!
Bir kavga, beş kill ve titreyen bir el. Bu pentayı uzun süre anlatırım!
""")
_desc("quadra", "quadra", """
{c} ile dört kişiyi arka arkaya indirdim, pentaya bir kişi kaldı. O beşinci hâlâ aklımda!
Dört kill aldım, sevinmem gerekirken eksik olan beşinciye üzüldüm. İnsanoğlu doymuyor!
""")
_desc("triple_death", "triple kills_then_death", """
{c} ile üç kişiyi indirdim, ardından sıra bana geldi. Sevincim gri ekranda yarım kaldı!
Üç kişiyi aldım, bir tane daha derken düştüm. Açgözlülüğün canlı kaydı burada!
""")
_desc("triple", "triple", """
{c} ile kavgaya girdim, karşı takımdan üç kişi eksildi. Triple kill böyle geldi!
Üç kişi geldi, üçü de aynı kavgada düştü. Sayarken ben de şaşırdım!
Tek kill ararken triple kill buldum. Ekipten hâlâ bir teşekkür bekliyorum!
""")
_desc("double_death", "double kills_then_death", """
{c} ile ikisini aldım, sonra beni de aldılar. Yine de kârdayım, kimse itiraz etmesin!
İki kişiyi götürdüm, dönüş biletim yoktu. Kısa sürdü ama güzeldi!
""")
_desc("double", "double", """
{c} ile birine girdim, ikisi birden düştü. Double kill cebe girdi, yola devam!
İlkini indirdim, arkadaşı da peşinden geldi. İkisini de aynı kavgada aldım!
Bir kill için girdim, oyun ikincisini de verdi. İtiraz etmedim!
""")
_desc("solo", "solo", """
{c} ile bire bir kaldık, ayrılırken bir kişi eksikti. Asist yok, yardım yok, kill tamamen benim!
Bire bire geldi, ben de geri çevirmedim. Yardım gelmeden iş bitti!
""")
_desc("ace_win", "ace win_now", """
{c} ile son kavgayı aldık, karşı takımın beşi de düştü. Nexus'a giden yol açık kaldı ve maç bitti!
Son kavgada ace attık, onlar geri dönmeden maçı bitirdik. Döndüklerinde oynayacak maç yoktu!
""")
_desc("ace_baron", "ace_then_baron", """
Önce ace attık, sonra boş kalan baronu aldık. Karşı takım süre sayarken biz ganimet topladık!
""")
_desc("ace", "ace", """
{c} ile kavgaya katıldım, karşı takımın beşi de düştü. Ace geldi, meydan bize kaldı!
Bir kavga çıktı, bittiğinde karşıda kimse yoktu. Kimin başlattığını hâlâ tartışıyoruz!
Karşı takımın beşi de gri ekrana baktı. Bize de haritada rahat rahat gezmek kaldı!
""")
_desc("shutdown", "shutdown", """
{c} ile seri yapan rakibi indirdim, ödülü bana kaldı. Bu altınlar iyi günler için!
Üstünde ödül taşıyan rakip geldi, ödülü bana bıraktı. Teşekkürler, yine beklerim!
""")
_desc("fb_death", "first_blood kills_then_death", """
{c} ile ilk kanı aldım, çok geçmeden ben de düştüm. Erken sevincin faturası da erken geldi!
""")
_desc("first_blood", "first_blood", """
{c} ile maça girdim, ilk kanı ben aldım. Daha ısınmadan böyle bir giriş yaptık!
Maçın ilk kanı benden geldi. Bundan sonrası biraz da hava atma kısmı!
""")
_desc("steal", "steal", """
Karşı takım uğraştı, son vuruş bizden geldi. Buna hırsızlık değil zamanlama diyoruz!
{c} ile araya girdik, ellerindekini aldık. Emek onlardan, ganimet bizden!
""")
_desc("died_took", "death took_after", """
{c} ile düştüm ama ekip arkamdan işi bitirdi. Bu ölüm boşa gitmedi!
Ben yerdeyken ekip karşılığını aldı. Yem olmak da bir görev sayılır!
""")
_desc("ally_dragon", "ally_multi dragon", """
{a} kavgada karşı takımı dağıttı, ejder de bize kaldı. Bana düşen, güzel bir seyir oldu!
""")
_desc("baron", "baron", """
{c} ile baronun başındaydık, sonunda mor güç bize geldi. Sıra kulelerde!
Baronu aldık, nasıl aldığımızı ben de tam anlamadım. Önemli olan buff bizde!
""")
_desc("dragon", "dragon", """
{c} ile ejdere gittik, eli boş dönmedik. Ejder bizim takımda, güç üstümüzde!
Ejder için geldik, ejderle döndük. Bir sonrakine de talibiz! | -death
""")
_desc("win", "win_now", """
{c} ile son noktayı koyduk, zafer ekranı geldi. Şimdi herkes maçı kendisinin taşıdığını söyleyecek!
Terledik, bağırdık, sonunda kazandık. Zafer ekranını görünce ses kanalı şenlendi!
""")
_desc("loss", "loss_now", """
{c} ile elimden geleni yaptım, maç yine onlara gitti. Suçlu arama çalışmaları başladı!
Kazanacaktık, kaybetmeyi başardık. Bir maç daha dediğimizi duyar gibisiniz!
""")
_desc("kill_death", "kill kills_then_death", """
{c} ile birini aldım, hemen ardından ben de düştüm. Takas mı desem, kader mi desem bilemedim!
Kill geldi, keyfini gri ekranda sürdüm. En azından giderken yalnız değildim!
Önce ben onu aldım, sonra beni aldılar. Hesap bir bir, yolumuza bakıyoruz!
""")
_desc("death_tower", "tower death", """
Kule altına girdim, çıkışı bulamadım. Kulenin bana olan sevgisi ağır bastı!
""")
_desc("death", "death", """
{c} ile iyi gidiyordum, bir adım fazla attım. Sonrası gri ekran ve uzun bir sessizlik!
{e} geldi, planlarım bitti. Yerden haritayı izlemek de ayrı bir keyif!
Kaçarım sandım, kaçamadım. Yine de kamera açısı güzeldi!
Ava çıkmıştım, av ben oldum. Bu ölümün hesabını bir sonraki kavgada soracağım!
{c} ile kahraman olacaktım, yerde kaldım. Cesaret vardı, can yetmedi!
""")
_desc("escape", "escape", """
{c} ile kapana girdim, kıl payı kurtuldum. Kalbim hâlâ koşuyor!
Öldüm derken sıyrılıp çıktım. Azrail bugün beni evde bulamadı!
""")
_desc("ally_multi", "ally_multi", """
{a} kavgaya girdi, karşı takım toparlanamadı. Bana da alkışlamak kaldı!
""")
_desc("enemy_multi", "enemy_multi", """
{x} karşıda coştu, bizi sırayla topladı. Adamı biz besledik, şimdi o bizi yiyor!
""")
_desc("enemy_ace", "ace_enemy", """
Kavgaya beş kişi girdik, hiçbirimiz çıkamadık. Gri ekranda sohbet yine de güzeldi!
""")
_desc("baron_lost", "baron_enemy", """
Baron bizim diyorduk, karşı takım aldı gitti. Bize de arkasından el sallamak kaldı!
""")
_desc("kill", "kill", """
{c} ile birini daha listeden sildim. Karşı taraf bir kişi eksildi, yola devam!
Karşı takımdan birini daha uğurladım. Kısa sürdü, temiz bitti!
""")
_desc("no_ulti", "cue_no_ulti", """
Ultim var sandım, meğer yokmuş. Kendimi kandırmanın bedelini orada ödedim!
{c} ile ultiye güvendim, ulti bana güvenmedi. Bekleme süresi hâlâ gülüyor!
""")
_desc("sorry", "cue_sorry", """
Pardon dedim ama iş işten geçmişti. Hata bende, bu sefer inkâr yok!
""")
_desc("mute", "cue_mute", """
Dinledim, dinledim, sonunda mute attım. Maç o andan sonra gözüme daha güzel göründü!
""")
_desc("sold", "cue_sold", """
Destek beklerken satışa geldik. Komisyonumu hâlâ alamadım!
""")
_desc("swarm", "cue_swarm", """
Bir kişi beklerken kalabalık geldi, saymayı bıraktım. Bu kadar ilgiye alışık değilim!
""")
_desc("how_died", "cue_how_died", """
Bir anda düştüm, nasıl olduğunu ben de anlamadım. Gören varsa anlatsın!
""")
_desc("tower_shot", "cue_tower_shot", """
Kule yine beni seçti, sebebini ben de çözemedim. Bu kulenin benimle özel bir derdi var!
""")
_desc("dodge", "cue_dodge", """
{c} ile bir adım yana kaydım, yetenek boşa gitti. Beni vurmak isteyen randevu alsın!
Yetenek geldi, ben orada yoktum. Temiz bir sıyrılış oldu!
""")
_desc("ulti_hit", "cue_ulti_hit", """
{c} ile ultiyi tam yerine bıraktım. Gerisini konuşmaya gerek yok!
Bir ulti attım, ortalığın havası değişti. Alkışları buraya alalım!
""")
_desc("fear_steal", "cue_fear_steal", """
Çalacaklar diye ödüm koptu, başından ayrılmadım. Hırsız alarmı gibi bekledim!
""")
_desc("no_no", "cue_no_no", """
Hayır diye bağırdım, oyun beni dinlemedi. Kaç kere söylediğimi sayan varsa yazsın!
""")
_desc("ff", "cue_ff", """
Ses kanalında ff lafı döndü, biz yine oynamaya devam ettik. Klavyeyi bırakmaya niyetim yok!
""")
_desc("bug", "cue_bug", """
Oyun mu bozuk ben mi, hâlâ karar veremedim. Kayıt ortada, kararı size bırakıyorum!
""")
_desc("said_kill", "cue_said_kill", """
Beklediğimiz kill sonunda geldi. Moral yerine oturdu, sesimiz açıldı!
""")
_desc("fight", "fight", """
{c} ile kavganın ortasına düştüm, ekran yetmedi. Kim kime vurdu, tekrar izlemeden anlaşılmıyor!
Bir kişiye bakmaya gittik, haritanın yarısı oraya geldi. Kavga tam bir düğün gibiydi!
""")
_desc("laugh", "laugh", """
Ciddi oynayacaktık, bir laf her şeyi bitirdi. Gülmekten oyuna dönemedik!
{c} ile oynuyordum, ekip beni güldürdü, tuşları karıştırdım. Bu ses kanalı kapatılsın!
Oyun bir yana, kahkaha bir yana. Bu ekiple ciddiyet iki saniye sürüyor!
Gülmekten karnıma ağrı girdi. Oyun oynamaya sonra devam ederiz!
{c} ekranda, biz kahkahadayız. Bu ekiple düzgün maç bitmez!
""")
_desc("argue", "argue", """
Rakibi bıraktık, kendi aramızda hesaplaştık. Bu takıma ormancı değil hakem lazım!
{c} ile oynarken bir yandan da takıma laf yetiştirdim. Sabrım bir yere kadarmış!
Konuşarak çözeriz dedik, sesler biraz daha yükseldi. Herkes haklı, kimse hatalı değil!
""")
_desc("surprise", "surprise", """
Gözümle gördüm, yine de inanmadım. Bu sahnenin tekrarını ben de izledim!
{c} ile artık hiçbir şeye şaşırmam diyordum. Bu sahne beni haksız çıkardı!
Olmaz dediğim şey ekranda oldu. Ağzım bir süre açık kaldı!
""")
_desc("scream", "scream", """
Sakin başladım, bağırarak bitirdim. Komşular duyduysa kusura bakmasın!
{c} ile oynarken sesim benden önce çıktı. Kulaklığınızı biraz kısın!
Mikrofonum bugün benden şikâyetçi. Haklı, bir şey diyemiyorum!
""")
_desc("talk", "talk", """
Maç bir yanda, muhabbet bir yanda. Konu yine bambaşka bir yere gitti!
{c} ile oynuyorum ama aklım sohbette. Kayıt açıkmış, artık çok geç!
İki kelime edecektik, konu uzadı da uzadı. Bu ekiple ses açıksa konu bitmez!
Oyun arka planda kaldı, söz bize geçti. Susmak bu ekibin becerebildiği bir şey değil!
{c} işine baktı, biz lafa daldık. Skor tabelası bizi bir süre bekledi!
Bir cümleyle başladı, konu konuyu açtı. Kaydı kapatmak da kimsenin aklına gelmedi!
Mikrofon açıkken bizi kimse durduramıyor. Oyunun sesini bile bastırdık!
Ciddi ciddi konuşacaktık, üç saniye sürdü. Sonrası bildiğiniz gibi!
Sohbet öyle bir yere geldi ki oyunu unuttuk. Dinleyen varsa bir yorum da ondan gelsin!
Biri konu açtı, diğerleri kapatamadı. Kulaklığınızı takın, çok konuşuyoruz!
{c} ile maçtayım ama asıl program ses kanalında. Yayın akışı bize ait!
Muhabbet öyle güzeldi ki kesmeye kıyamadım. Buyurun, siz de masaya oturun!
Taktik konuşacaktık, laf lafı açtı. Taktik hâlâ bekliyor!
""")
_desc("clutch", "clutch shooter", """
Tek başıma kaldım, bütün iş bana düştü. Kalbim ayak sesimden yüksek attı!
""")
_desc("fps_multi", "fps_multi shooter", """
Sırayla geldiler, sırayla gittiler. Toplam {n} kill, şarjör hâlâ sıcak!
""")
_desc("headshot", "headshot shooter", """
Kaska güvendi, kafadan gitti. Beceri mi şans mı, kararı size bırakıyorum!
""")
_desc("defense", "defense shooter", """
Üstümüze geldiler, yerimizden oynamadık. Bu kapıdan bugün geçiş yok!
""")
_desc("extract", "extract shooter", """
Çantayı doldurdum, sağ salim çıktım. Tahliye geldiğinde ben de şaşırdım!
""")
_desc("extract_fail", "extract_fail shooter", """
Çanta doldu ama ben çıkamadım. Ganimetler rakibe emanet, iyi baksınlar!
""")
_desc("general", "", """
Silmeye gitmiştim, paylaşmaya karar verdim. Maçtan bende kalan sahne bu!
Bu klibi atlayacaktım, içim elvermedi. Kısa bir sahne, alın sizde de dursun!
Klasörü karıştırırken karşıma çıktı. Maçtan küçük bir parça, buyurun!
{c} ile oynadığım maçtan bir parça. Kesmek istedim, kesemedim!
""")

# ===================================================================== a long video's description

# the first paragraph: the match in one or two sentences
_block("intro", 0, "", "talk", """
{c} ile {k} kill aldığım, pentayı da gördüğüm bu maçı yine de kaybettik! | +penta +loss +scored
{c} ile penta attığım, üstüne maçı da aldığımız bir gün: her şey yerli yerinde! | +penta +win
{c} ile bir kavgaya girdim, penta geldi. Bu maçın hikâyesi orada başlıyor! | +penta
Geride kaldığımız, bitti dediğimiz bir maçı çevirdik. Baştan sona kaydı burada! | +comeback +win
{c} ile geriye düştüğümüz bir maçı geri aldık. Erken sevinen taraf bu sefer biz değildik! | +comeback +win
{c} ile {k} kill aldım, maçı da kazandık! | +kills_many +win
{c} ile {k} kill aldım, yetmedi, maçı kaybettik! | +kills_many +loss
{c} ile {d} kere öldüğüm ama sonunda kazandığımız bir maç! | +deaths_many +win
{c} ile {d} kere öldüm, maç da benimle birlikte gitti! | +deaths_many +loss
{c} ile girdiğim, inişi çıkışı bol bir maçı kazandık! | +win
{c} ile elimden geleni yaptığım bir maç, sonu istediğimiz gibi olmadı! | +loss
{c} ile girdiğim bir maç: kavga da var, kahkaha da! | +laugh
{c} ile girdiğim, kavgası da sohbeti de bol bir maçla karşınızdayım!
Beklemeleri attım, kavgaları ve sohbeti bıraktım: bir maçın en dolu hali burada!
""", fmt="long", kind="intro")

# the story, by part of the match (SKELETONS says in which order the parts come)
_block("start", 0, "", "talk", """
İlk kanı ben aldım, yani daha ısınmadan havaya girdik. | +first_blood
Maçın ilk kanı benden geldi, moral de erkenden yerine oturdu. | +first_blood
İlk kan karşı tarafa gitti, maça bir adım geriden başladık. | +fb_enemy
İlk kanı bizim takım aldı, başlangıç hiç fena değildi. | +fb_ally
""", fmt="long", kind="story")
_block("fight", 0, "", "talk", """
{m}. dakikada girdiğim kavgada beş kişiyi arka arkaya indirdim ve pentayı tamamladım. | +penta +minute
Bir kavgada beş kişiyi arka arkaya indirdim ve pentayı tamamladım. | +penta
{m}. dakikada dört kişiyi arka arkaya aldım, penta bir kişiyle kaçtı. | +quadra +minute
Bir kavgada dört kişiyi aldım, penta bir kişiyle kaçtı. | +quadra
{m}. dakikadaki kavgada üç kill aldım, maçın en sıcak yerlerinden biri orasıydı. | +triple +minute
Bir kavgada üç kill aldım, maçın en sıcak yerlerinden biri orasıydı. | +triple
{m}. dakikada iki kişiyi peş peşe indirdim, keyfim yerine geldi. | +double +minute
İki kişiyi peş peşe indirdiğim kavgada keyfim yerine geldi. | +double
Seri yapan rakibi indirip ödülünü de aldım. | +shutdown
Maçı {k} kill, {d} ölüm ve {as} asist ile kapattım. | +scored
""", fmt="long", kind="story")
_block("team", 0, "", "talk", """
Takım kavgalarında karşı tarafı {ac} kez komple yere serdik. | +aces_two
Bir takım kavgasında karşı tarafın beşi de yere düştü, harita bize kaldı. | +ace
Karşı takımın uğraştığı baronu ellerinden aldık, asıl keyif oradaydı. | +baron_steal
Karşı takımın kestiği ejderi son vuruşla biz aldık. | +dragon_steal
Baronu da biz aldık, sonrasında kulelere daha rahat yürüdük. | +baron
Haritada {dr} ejder topladık, çukurun kirası bize yattı. | +dragons_two
Kavgalarda {a} iyi iş çıkardı, bana bazen izlemek kaldı. | +ally_multi
""", fmt="long", kind="story")
_block("trouble", 0, "", "talk", """
{e} beni tam {en} kere öldürdü, bir yerden sonra inatlaştık. | +nemesis
Arada {d} kere gri ekrana baktım, onları da saklamadım. | +deaths_many
Baron karşı takıma gidince işler biraz karıştı. | +baron_enemy
Karşı takım bir kavgada beşimizi de yere serdi, o anları da kesmedim. | +ace_enemy
Karşıda {x} bir ara fena coştu, hepimiz payımızı aldık. | +enemy_multi
Kule altında kahramanlık yapayım derken yerde kaldığım da oldu. | +tower +death
Ses kanalında tansiyonun yükseldiği anlar da var, takım içi hesaplaşma eksik olmadı. | +argue
""", fmt="long", kind="story")
_block("voice", 0, "", "talk", """
Oyundan çok güldüğümüz yerler de oldu, onları kesmeye kıyamadım. | +laugh
Ses kanalında bağırdığım yerler için kulaklığı biraz kısmanızı öneririm. | +scream
Arada konu oyundan kopup bambaşka yerlere gitti. | +talk
""", fmt="long", kind="story")
_block("end", 0, "", "talk", """
Geride başladığımız maçı çevirdik ve zafer ekranını gördük! | +comeback +win
Sonunda nexus düştü, zafer ekranı bize geldi! | +win
Sonuç bizim istediğimiz gibi olmadı ama kolay da teslim olmadık! | +loss
Boş anları attım, geriye maçın dolu dolu hali kaldı.
""", fmt="long", kind="story")

SKELETONS = (
    ("start", "fight", "team", "end"),
    ("fight", "team", "trouble", "end"),
    ("start", "trouble", "fight", "end"),
    ("trouble", "fight", "voice", "end"),
    ("fight", "trouble", "voice", "end"),
    ("start", "team", "trouble", "end"),
    ("start", "fight", "trouble", "end"),
    ("team", "trouble", "voice", "end"),
)

# what viewers should write in the comments ("... ve ___ yorumlarda paylaşmayı unutmayın")
_block("topic", 0, "", "talk", """
sizin penta atıp kaybettiğiniz maçı | +penta +loss
sizin en unutamadığınız pentanızı | +penta
sizin en geriden çevirdiğiniz maçı | +comeback +win
sizi en çok öldüren şampiyonu | +nemesis
sizin en çok kill aldığınız maçı | +kills_many
sizin en çok öldüğünüz ama kazandığınız maçı | +deaths_many +win
rakibin elinden kaptığınız en güzel ganimeti | +steal
sizin en son attığınız ace anını | +ace
takımla yaşadığınız en saçma tartışmayı | +argue
sizi oyunda en çok güldüren anı | +laugh
bu maçı sizce kimin taşıdığını | +win
bu maçın sizce nerede kaçtığını | +loss
bu maçta en beğendiğiniz anı
sizin en sevdiğiniz şampiyonu | +lol
""", fmt="long", kind="topic")

_hook("praise", "cue_praise", "power", """
EKİPTEN TAM NOT GELDİ
BUNA ALKIŞ GELDİ BİZDEN
""")
_hook("nice_try", "cue_nice_try", "comic", """
İYİ DENEDİ AMA OLMADI
""")
_hook("carry", "cue_carry", "power", """
BU MAÇI KİM TAŞIYOR
YÜK TEK KİŞİNİN SIRTINDA
""")
_ask("praise", "cue_praise", """
Sizin ekip birbirini hiç över mi?
Sence bu övgü hak edildi mi?
""")
_ask("nice_try", "cue_nice_try", """
Bu denemeye sen saygı duyar mıydın?
Denemek mi iyi, geri durmak mı?
""")
_ask("carry", "cue_carry", """
Sence bu takımı kim taşıyor?
Taşıyan mı yorulur, taşınan mı?
""")
_desc("praise", "cue_praise", """
Bu ekipten övgü duymak kolay değil. Duyunca hemen kaydettim!
Laf sokmayı beklerken övgü çıktı. Böyle günler takvime işaretlenir!
""")
_desc("nice_try", "cue_nice_try", """
İyi denedi, hakkını verelim. Ama sonuç istediği gibi olmadı!
""")
_desc("carry", "cue_carry", """
Takım taşımak kolay iş değil. Bel ağrısı da cabası!
""")


# ===================================================================== a second round of Shorts titles (same tags as the
# first block of that situation)


def _more(key: str, lines: str) -> None:
    b = next(x for x in BLOCKS if x["key"] == key and x["kind"] == "title" and x["fmt"] == "short")
    BLOCKS.append({**b, "lines": [ln.strip() for ln in lines.strip().splitlines() if ln.strip()]})


_more("kill", """
t SELAMLAŞMADIK BİLE, KILL GELDİ!
t {c} YAKLAŞTI, SOHBET KISA SÜRDÜ!
t {c} İLE TIKLADIM, BİR KİŞİ SİLİNDİ!
p {c} İLE İMZAYI ATTIM, KILL ONAYLANDI!
p KILL SESİ GELDİ, GERİSİ TEFERRUAT!
c {c} İLE ALDIM, RAKİP MOLA VERDİ!
c {c} İLE KILL GELDİ, EGO BİR TIK ARTTI!
""")
_more("tower", """
t {c} KULEYİ SAYMADI, KILL ALDI! | +kill
p {c} İLE KULE ALTI BASKINI, KILL CEPTE! | +kill
c {c} KULEYE MİSAFİR, KILL İKRAM EDİLDİ! | +kill
t {c} KULEYLE KAVGA ETTİ, KULE KAZANDI! | +death @sad
c {c} KULEYİ HAFİFE ALDI, BEDELİ BANA KALDI! | +death @sad
""")
_more("dragon", """
t EJDER TEK BAŞINAYDI, BİZ KALABALIK GELDİK!
t {c} İLE EJDERE GİTTİK, PULUNU ALDIK!
p {c} İLE EJDER BİZİM, HARİTA DA BİZE BAKAR!
p EJDER HANEMİZE YAZILDI, SIRADAKİ GELSİN!
c {c} İLE EJDERİ ALDIK, TASMA BAKIYORUZ!
c EJDERİ ALDIK, KANAT İSTEYEN SIRAYA GİRSİN!
""")
_more("baron", """
t BARON ÇUKURUNA GİRDİK, KRAL GİBİ ÇIKTIK! | -death
t {c} BARONU GÖZÜNE KESTİRDİ, BARON GİTTİ!
p BARON GİTTİ, GÜÇ BİZE GEÇTİ!
p {c} İLE BARON ALDIK, RAKİP DÜŞÜNSÜN!
c {c} İLE BARONU ALDIK, MOR BANA YAKIŞTI!
""")
_more("baron_steal", """
t {c} DAVETSİZ GELDİ, BARONLA AYRILDI! | -death
c {c} VARKEN BARON KİLİTLENSİN!
""")
_more("dragon_steal", """
t ONLAR EJDERİ YORDU, KAPANIŞ BİZDEN!
t {c} GÖZ KIRPTI, EJDER EL DEĞİŞTİRDİ!
p {c} VARSA EJDERE ALARM TAKIN!
c {c} İLE EJDER ÇALDIK, KANIT YOK!
""")
_more("win", """
t BİR NEXUS EKSİLDİ, BİR ZAFER EKLENDİ!
t {c} İLE BAŞLADIM, MAÇ GALİBİYETLE BİTTİ!
p GALİBİYET CEPTE, SIRADAKİ MAÇ DÜŞÜNSÜN!
p {c} İMZAYI ATTI, MAÇ BİZE YAZILDI!
c {c} İLE MAÇI KAPATTIK, GG DİYEN DİYENE!
c {c} İLE KAZANDIK, RAKİP RÖVANŞ İSTER!
""")
_more("loss", """
t NEXUS ÜZÜLDÜ, BİZ DAHA ÇOK ÜZÜLDÜK!
t {c} İLE UĞRAŞTIM, NEXUS YİNE DÜŞTÜ!
p BUGÜN OLMADI, BİR SONRAKİNE BİLENDİK!
p {c} İLE YENİLDİK, BAŞIMIZ HÂLÂ DİK!
c {c} İLE KAYBETTİM, KLAVYE ŞAHİDİMDİR!
c {c} İLE YENİLDİM, BUGÜN KONUŞMAYALIM!
""")
_more("fight", """
t {c} HAZIRDI, BÜTÜN HARİTA GELDİ!
p {c} MEYDANDA, EKRANDA YER KALMADI!
p HERKES AYNI ANDA BASTI, EKRAN AYDINLANDI!
c {c} İLE DÖVÜŞTÜK, EKRAN KARTI TERLEDİ!
c KAVGAYI AYIRMAYA GELDİK, BİZ DE KARIŞTIK!
""")
_more("comeback", """
t MAÇIN BAŞI ONLARIN, SONU BİZİM!
t SKOR KÖTÜYDÜ, SONUÇ ŞAHANE!
t {c} İLE FARKI YEDİK, FARKI GERİ VERDİK!
c {c} DOKTOR ÇIKTI, MAÇ HAYATA DÖNDÜ!
""")
_more("shutdown", """
p SERİ SAYACI DURDU, DURDURAN BENİM!
p {c} SERİYE NOKTA KOYDU, ALTIN BENDE!
c ADAM YÜRÜYEN KUMBARAYDI, KIRDIM!
c {c} İLE ÖDÜL KAPTIM, VERGİSİ YOK!
""")
_more("first_blood", """
t SESSİZ BAŞLADIK, İLK KANLA SES GELDİ!
p {c} PERDEYİ İLK KANLA AÇTI!
c {c} İLE İLK KAN, SIRADAKİ LÜTFEN!
""")
_more("solo", """
p DÜELLO İSTEDİ, SONUÇ BİR SIFIR!
p {c} VARKEN YARDIMA GEREK YOK, SOLO ALDIM!
c SOLO KILL GELDİ, KAMERA NEREDEYDİ!
""")
_more("argue", """
t RAKİP TAKIM OYNUYOR, BİZ TARTIŞIYORUZ!
p KİM HAKLI BİLMİYORUM, SES REKORU KIRILDI!
c {c} SUSTU, BİZİM EKİP SUSMADI!
c {c} İLE OYNUYORUM, HAKEMLİK DE BANA KALDI!
""")
_more("laugh", """
t {c} OYNADI, BİZ KAHKAHAYA BOĞULDUK!
p {c} İLE MAÇ YAPIYORUZ, GÜLMEK SERBEST!
c NEFES ALAMIYORUM, OYUN KENDİ KENDİNE GİTSİN!
""")
_more("surprise", """
t {c} İLE ALIŞTIM DEDİM, OYUN ŞAŞIRTTI!
p {c} EKRANDAYDI, BEN DONUP KALDIM!
c GÖZÜM BANA YALAN SÖYLEMEZ DERDİM, SÖYLEDİ!
""")
_more("scream", """
t SESSİZ OYNAYACAKTIM, ÇIĞLIK ÇIKTI!
t {c} İLE SAKİNDİM, SESİM TAVANI BULDU!
p MİKROFON YANDI, SESİM HÂLÂ ÇIKIYOR!
c {c} SUSUYOR, BEN BAĞIRIYORUM!
c {c} İLE BAĞIRDIM, KOMŞU KAPIYI ÇALAR!
""")
_more("escape", """
c {c} YIRTTI, BEN TERLEDİM!
""")
_more("double", """
p {c} İLE BİR YETMEDİ, DOUBLE YAPTIM!
""")
_more("quadra", """
p {c} İLE DÖRT KİŞİ, QUADRA YAZILDI!
""")
_more("clutch", """
t TEK KALDIM, KALABALIK BENİ YENEMEDİ!
p SON ADAM BENDİM, SON GÜLEN DE BEN! | -death
c TEK BAŞIMAYIM, NABIZ KULAKLIKTA!
""")
_more("fps_multi", """
t ŞARJÖR BOŞALDI, MEYDAN DA BOŞALDI!
c KALABALIK GELDİLER, YER BULAMADILAR!
""")
_more("headshot", """
t TEK NOKTAYA BAKTIM, HEADSHOT GELDİ!
p BAŞA OYNADIM, BAŞTAN ALDIM!
c HEADSHOT ATTIM, GÖZLÜĞÜME TEŞEKKÜRLER!
""")
_more("defense", """
t KAPIYI ZORLADILAR, AÇAN OLMADI!
c BURASI BİZİM, GEÇİŞ ÜCRETLİ!
""")
_more("extract", """
c SAĞ ÇIKTIM, ANNEM RAHAT UYUSUN!
""")
