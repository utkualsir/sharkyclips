"""The rest of the "My style" bank (1.2.124, see stylebank.py): long-video titles, the hook on the picture, the
question at the end, the sentences of a description and the match story of a long video. Same rules: hand-written,
every line needs proven facts, a name never carries an ending."""

from __future__ import annotations

from .stylebank import _block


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
t {c} İLE PENTA ATTIM, BEŞİNİ DE GÖMDÜM, SONUÇ YİNE BOZGUN!
t PENTA ATTIĞIM MAÇI KAYBETTİK, BU TAKIMA DAHA NE YAPAYIM?!
t BEŞ KİŞİYİ TEK BAŞIMA SİLDİM, TAKIM SONUNDA MAÇI ÇÖPE ATTI!
t {c} İLE 1v9 OYNADIM, PENTA BİLE BU MAÇI KURTARMADI!
c {c} BEŞİNİ DE KESTİ, TAKIM MAÇI ELİYLE HEDİYE ETTİ!
c PENTA VAR, GALİBİYET YOK: BU TAKIMLA OYNAMAK İŞKENCE!
""")

_long("penta_win", 262, "penta win", "penta", """
p {c} İLE PENTA ATTIM, NEXUS'U DA BAŞLARINA YIKTIK!
p BEŞ KİŞİYİ HARİTADAN SİLDİM, ARDINDAN MAÇI DA SÖKE SÖKE ALDIK!
p {c} KUDURDU: ÖNCE PENTA, SONRA GALİBİYET, RAKİP DAĞILDI!
t PENTA ATIP MAÇI KAZANDIM, HÂLÂ BANA LAF EDEN VAR MI?!
c PENTAYI BEN ATTIM, MAÇI BEN TAŞIDIM, TAKIM SADECE İZLEDİ!
c {c} İLE BU TAKIMI PENTAYLA TAŞIDIM, BELİM KIRILDI AMA KAZANDIK!
""")

_long("penta", 200, "penta", "penta", """
p {c} İLE KARŞI TAKIMI KOMPLE HARİTADAN SİLDİM, PENTA BENİM!
p PENTA ATTIM, KARŞI TAKIMDA AYAKTA DURAN KİMSE KALMADI!
p {c} İLE TEK KOMBODA BEŞ KİŞİ: PENTA DEDİĞİN BÖYLE ATILIR!
p BEŞİNİZ BİRDEN GELDİNİZ, PENTAYI BANA ELLERİNİZLE VERDİNİZ!
t PENTAYA KADAR TEK BAŞIMA KESTİM, TAKIM NEREDEYDİ BE?!
c {c} PENTA ATARKEN BİZİM EKİP UZAKTAN BAKTI, HELAL OLSUN!
""")

_long("quadra", 190, "quadra", "power", """
p {c} İLE DÖRT KİŞİYİ PARÇALADIM, BEŞİNCİ KAÇACAK DELİK ARADI!
p DÖRT KİŞİYİ PEŞ PEŞE BİÇTİM, KARŞIDA SAĞLAM KLAVYE KALMADI!
t QUADRA ATTIM, PENTAMI KİM YEDİYSE ÇIKSIN ORTAYA, KONUŞALIM!
t {c} İLE PENTAYA TEK KİŞİ KALMIŞTI, BU ŞANSA İSYAN EDİYORUM!
p {c} DÖRDÜNÜ GRİ EKRANA YOLLADI, BU LOBİDE RAKİBİ YOK!
c DÖRT KİŞİYİ BEN KESTİM, SES KANALINDA YİNE HERKES KONUŞUYOR!
""")

_long("triple", 150, "triple", "power", """
p {c} İLE ÜÇ KİŞİNİN ORTASINA DALDIM, ÜÇÜNÜ DE HARİTADAN SİLDİM!
p ÜÇ KİŞİ ÜSTÜME GELDİ, ÜÇÜ DE KLAVYEYİ BIRAKIP GİTTİ!
p {c} KORİDORDA ÜÇ KİŞİLİK KATLİAM YAPTI, YAKLAŞAN ÖLÜR!
t ÜÇ KİŞİYİ BEN KESTİM, BU TAKIM HÂLÂ BENDEN KILL BEKLİYOR!
t TRIPLE ATTIM, ŞANSTI DİYEN VARSA BİR SONRAKİ MAÇA GELSİN!
c {c} ÜÇ KİŞİYLE BOĞUŞURKEN BİZİMKİLER HÂLÂ FARM KASIYORDU!
""")

_long("carry_win", 235, "kills_many win", "win", """
p {c} İLE {k} KILL ALDIM, KARŞI TAKIMI DAĞITIP KAZANDIK!
p {k} KİŞİYİ GÖMDÜM, MAÇI DA SÖKÜP ALDIK, İTİRAZI OLAN GELSİN!
t {k} KILL ALDIM, BU TAKIMI TAŞIYA TAŞIYA ZOR KAZANDIK!
p {c} {k} KİŞİYİ YERE SERDİ, KARŞI TAKIM ÇÖZÜLDÜ, KAZANDIK!
c {k} KILL BENDE, MAÇ BİZDE, HÂLÂ BEN TAŞIDIM DİYENLER VAR!
c {c} İLE {k} KILL: 1v9 DEDİKLERİ ŞEY TAM OLARAK BU, KAZANDIK!
""")

_long("carry_loss", 236, "kills_many loss", "sad", """
t {k} KİŞİYİ GÖMDÜM, TAKIM MAÇI YİNE ELİYLE VERDİ, KAYBETTİK!
t {c} İLE {k} KILL ALDIM, DAHA NE YAPABİLİRİM?! YİNE KAYBETTİK!
t BİR MAÇTA {k} KILL ALIP KAYBETMEK NEDİR YA, BU NASIL TAKIM?!
p {c} İLE {k} KİŞİ KESTİM, KAYBETSEK DE KORİDORUN SAHİBİ BENİM!
c {k} KILL YETMEDİ, BU TAKIMI TAŞIYACAK ADAM DOĞMADI, KAYBETTİK!
c {c} İLE {k} KILL, SONUÇ YİNE BOZGUN: BU TAKIM TAŞINMIYOR!
""")

_long("feed_win", 230, "deaths_many win", "win", """
c {d} KERE ÖLDÜM, TAKIM BENİ SIRTINDA TAŞIDI, YİNE KAZANDIK!
c {c} İLE {d} KEZ GÖMÜLDÜM, MAÇI YİNE ALDIK, RAKİP ÇILDIRDI!
p {d} KERE ÖLDÜRDÜNÜZ, MAÇI YİNE ALAMADINIZ, AĞLAYIN!
c GRİ EKRANA YERLEŞTİM, {d} ÖLÜMLE MAÇ KAZANDIM, BELEŞ GALİBİYET!
t {c} {d} KERE ÖLDÜ, BU MAÇI NASIL KAZANDIK BEN DE BİLMİYORUM!
c {c} İLE {d} ÖLÜM: BEN BATIRDIM, TAKIM KURTARDI, KAZANDIK!
""")

_long("feed_loss", 228, "deaths_many loss", "sad", """
c {c} İLE GRİ EKRANA TAŞINDIM: {d} ÖLÜM, BİR BOZGUN!
t {d} KERE GRİ EKRANA BAKTIM, MAÇI VERDİK, TAKIM NEREDEYDİ?!
t {c} İLE {d} ÖLÜM: BU MAÇI BANA KİM OYNATTI, KAYBETTİK!
c KARŞI TAKIM BENİ {d} KERE YEDİ, KAYBETTİK, GERİSİNİ SORMAYIN!
p {d} KERE ÖLDÜM, KAYBETTİK, RÖVANŞTA HEPSİNİ GÖMECEĞİM!
""")

_long("nemesis", 215, "nemesis", "death", """
c {e} BENİ {en} KERE ÖLDÜRDÜ, ARTIK AKRABA SAYILIRIZ!
t {e} BENİ {en} KERE GÖMDÜ, BU ŞAMPİYON YASAKLANSIN ARTIK!
t {c} İLE NEREYE GİTSEM {e} ORADA: {en} KERE ÖLDÜRDÜ BENİ!
p {e} {en} KERE ALDI BENİ, BİR DAHAKİ MAÇTA HARİTADAN SİLECEĞİM!
t {c} İLE MAÇ BOYU {e} KOVALADI, {en} KERE YAKALANDIM!
c {c} YİNE {e} KARŞISINDA, {en} ÖLÜM OLDU, TAKIM NEREDE?!
""")

_long("comeback", 250, "comeback win", "win", """
p GERİDEN GELDİK, HEPSİNİ EZDİK, GALİBİYETİ ZORLA KOPARDIK!
p {c} İLE BİTTİ DENEN MAÇI ÇEVİRDİK, RAKİP KLAVYE KIRDI!
p ERKEN SEVİNEN RAKİBİ NEXUS'UNA GÖMDÜK, MAÇI GERİ ALDIK!
t {c} İLE GERİDEN GELDİK, BU MAÇ BİTTİ DİYENLER NEREDE?!
p {c} YIKILMADI, FARKI KAPATTIK, SONUNDA YIKILAN ONLAR OLDU!
c TAKIM DAĞILDI, KAVGA ÇIKTI, MAÇI YİNE GERİDEN GELİP ALDIK! | +argue
""")

_long("steal_win", 255, "steal win", "steal", """
p BARON HIRSIZLIĞI TUTTU, RAKİP ÇÖZÜLDÜ, GALİBİYET BİZİM! | +baron_steal
p EJDERİ ÇALDIK, KARŞI TAKIM ÇÖKTÜ, SONRA MAÇI DA KAZANDIK! | +dragon_steal
p {c} İLE SON VURUŞU KAPTIK, KAZANDIK, RAKİP TOPARLANAMADI!
p {c} İLE HEM ÇALDIK HEM EZDİK, RAKİP TAKIM MAÇTAN SOĞUDU!
p KESEN ONLAR, ÇALAN BİZ, KAZANAN YİNE BİZ, HAZMEDEMEYEN ÇIKSIN!
""")

_long("steal", 185, "steal", "steal", """
p {c} İLE BURUNLARININ DİBİNE GİRDİK, SON VURUŞU BİZ VURDUK!
p ONLAR KESTİ, BİZ ÇALDIK, RAKİP ORMANCI OYUNDAN SOĞUDU!
p {c} VE EKİP ÇALDI, RAKİP UĞRAŞTIĞIYLA KALDI, AĞLAYIN!
c TAM SEVİNECEKLERDİ, ÇALDIK, RAKİP TAKIM BİRBİRİNE GİRDİ!
""")

_long("ace_win", 205, "ace win", "win", """
p ACE ATTIK, HEPSİNİ SİLDİK, RAKİP ÜSSÜNÜ KORUYAMADI BİLE!
p {c} İLE BEŞİNİ DE GÖMDÜK, RAKİP MAÇI BİR DAHA TUTAMADI!
p {c} VE EKİP KATLİAM YAPTI, MAÇ NEFES ALDIRMADAN BİTTİ! | -deaths_many -nemesis
c ACE ATTIK, KAZANDIK, ŞİMDİ SES KANALINDA KİM TAŞIDI KAVGASI!
p KARŞI TAKIMI TOPTAN GRİ EKRANA YOLLADIK, MAÇ DA BİZİM!
p {c} ÖNE ATLADI, KARŞI TAKIM YERE SERİLDİ, MAÇ DA BİZİM!
""")

_long("ace_loss", 206, "ace loss", "sad", """
t BEŞİ DE ÖLMÜŞTÜ, KAYBEDEN YİNE BİZ OLDUK, BU NASIL TAKIM?!
t {c} İLE ACE ATTIK, SONRA HER ŞEYİ ELİMİZLE BATIRDIK, KAYBETTİK!
t ACE ATAN TAKIM KAYBEDER Mİ?! BİZ KAYBETTİK, HELAL OLSUN!
t {c} İLE BEŞİNİ DE SİLDİK, SONRA MAÇI ÇÖPE ATTIK, KAYBETTİK!
p BEŞİNİ GÖMDÜK AMA KAYBETTİK, RÖVANŞTA HİÇ ACIMAK YOK!
""")

_long("baron_win", 180, "baron win", "win", """
p {c} İLE BARONU PARÇALADIK, ÖNÜMÜZE GELEN KULEYİ YIKTIK, KAZANDIK!
p BARONU ALDIK, KULE BIRAKMADIK, RAKİP KAÇACAK YER BULAMADI!
p {c} VE EKİP MOR GÜCÜ ALDI, KARŞI TAKIM NEFES ALAMADI!
p BARONDAN SONRA MAÇ KATLİAMA DÖNDÜ, GALİBİYET BİZİM!
""")

_long("fb_win", 170, "first_blood win", "win", """
p İLK KANLA GAZA GELDİK, NEXUS PATLAYANA KADAR HIZ KESMEDİK!
p {c} İLE İLK KANDA GÖMDÜM, MAÇ BİTENE KADAR ACIMADIK, KAZANDIK!
p DAHA İLK KANDA TİLT OLDULAR, GERİSİ KATLİAMDI, KAZANDIK!
p {c} İLK KANI ALDI, EKİP RAKİBİ SİLDİ, BAŞTAN SONA EZDİK! | -deaths_many -comeback
""")

_long("fb_loss", 172, "first_blood loss", "sad", """
t İLK KAN BİZDEYDİ, SONRA TAKIM DAĞILDI, MAÇI KAYBETTİK!
t {c} İLE MAÇI İLK KANLA AÇTIM, TAKIM REZİL KAPATTI, KAYBETTİK!
t İLK KAN BİZDE, MAÇ ONLARDA: BÖYLE MAÇ NASIL VERİLİR?!
t {c} İLK KANLA EZDİ, SONRA KİMSE OYUNA DÖNMEDİ, KAYBETTİK!
""")

_long("argue_win", 178, "argue win", "win", """
c BİRBİRİMİZİ YEDİK, SES KANALI YANDI, MAÇI YİNE KAZANDIK!
c {c} İLE TAKIMLA KAVGA EDE EDE RAKİBİ GÖMDÜK, KAZANDIK!
t BU TAKIMA KATLANDIM YA, GALİBİYETİ SONUNA KADAR HAK ETTİM!
c RAKİP BİZİ DEĞİL, BİZ BİRBİRİMİZİ BİTİRİYORDUK, KAZANDIK!
c {c} MAÇINDA HERKES BAĞIRDI, HERKES SUÇLADI, YİNE KAZANDIK!
""")

_long("argue_loss", 179, "argue loss", "rage", """
t RAKİBİ BIRAKIP BİRBİRİMİZİ YEDİK, SONUNDA MAÇI DA VERDİK!
t {c} İLE OYNADIM, RAKİP DEĞİL BU TAKIM BİTİRDİ BENİ, KAYBETTİK!
c KAYBETTİK, SES KANALINDA HERKES SUÇLU, KİMSE KABUL ETMİYOR!
c {c} MAÇINDA TAKIM İÇİ SAVAŞI KAZANAN YOK, MAÇI DA KAYBETTİK!
""")

_long("laugh_win", 176, "laugh win", "comic", """
c GÜLMEKTEN TUŞ GÖRMEDİK, RAKİBİ YİNE DE EZDİK, KAZANDIK!
c {c} İLE YERLERE YATA YATA MAÇ KAZANDIK, RAKİP ÇILDIRDI!
p GÜLEREK OYNADIK, GÜLEREK GÖMDÜK, BU MAÇ DA BİZİM!
c {c} MAÇINDA EKİP KOPTU, KİMSE CİDDİ OYNAMADI, YİNE KAZANDIK!
""")

_long("laugh_loss", 177, "laugh loss", "comic", """
c {c} İLE KAYBETTİK AMA BU KADAR GÜLDÜĞÜMÜZ MAÇ AZDIR!
c GÜLMEKTEN MAÇI VERDİK, KİMSE DE UTANMIYOR, KAYBETTİK!
c KAYBETTİK, SES KANALI HÂLÂ GÜLMEKTEN YERDE YATIYOR!
t {c} CİDDİYDİ, EKİP DEĞİLDİ, MAÇI GÜLE GÜLE VERDİK!
""")

_long("win", 110, "win", "win", """
p {c} İLE RAKİBİ DAĞITTIK, NEXUS'U DA ÜSTLERİNE YIKTIK!
p NEFES ALDIRMADIK, RAKİP TAKIM OYUNDAN SOĞUDU, KAZANDIK! | -deaths_many -comeback
p {c} VE EKİP HARİTAYI TEMİZLEDİ, MAÇ BİZİM! | -deaths_many
t BU TAKIMLA KAZANDIYSAK HERKESLE KAZANIRIZ, SİNİRİM BİTTİ!
c KAZANDIK, SES KANALINDA HERKES BEN TAŞIDIM DİYE BAĞIRIYOR!
p KARŞI TAKIMA GÜN YÜZÜ GÖSTERMEDİK, MAÇI SÖKÜP ALDIK! | -deaths_many -comeback
t {c} İLE BU TAKIMI ZOR TAŞIDIK AMA MAÇ YİNE BİZİM!
""")

_long("loss", 112, "loss", "sad", """
t BU TAKIMLA KAZANMAK İMKÂNSIZ, MAÇI YİNE ÇÖPE ATTIK!
t {c} İLE SONUNA KADAR SAVAŞTIM, MAÇI YİNE KAYBETTİK, YETER!
t KAZANILACAK MAÇ BÖYLE VERİLİR, HERKESE HELAL OLSUN, KAYBETTİK!
p {c} GERİ GELECEK, BU BOZGUNUN HESABI RÖVANŞTA SORULACAK!
c KAYBETTİK, KİMSE SUÇU KABUL ETMİYOR, SUÇLU HEP BAŞKASI!
""")

_long("first_blood", 100, "first_blood", "power", """
p DAHA MAÇ BAŞLAMADAN İLK KANI ALDIM, RAKİP OYUNA KÜSTÜ!
p {c} İLE İLK KANI DÖKTÜM, KORİDORDA KİMSEYE NEFES YOK!
t {c} İLK KANI ALDI, GERİSİNİ DE BEN YAPACAKSAM SÖYLEYİN!
""")

_long("shutdown", 105, "shutdown", "gold", """
p SERİ YAPAN ADAMI TEK ATTIM, BÜTÜN ALTINI BENDE KALDI!
p {c} İLE ŞİŞMİŞ ADAMI HARİTADAN SİLDİM, HAVASI SÖNDÜ!
t {c} SERİYİ BİTİRDİ, ALTINI KAPTI, ADAMI BESLEYEN UTANSIN!
""")

_long("argue", 90, "argue", "rage", """
c RAKİBİ UNUTTUK, MAÇ BOYU BİRBİRİMİZLE SAVAŞTIK!
t {c} İLE RAKİPLE DEĞİL, BİZİM TAKIMLA BOĞUŞTUM!
c SES KANALINDA KIYAMET KOPTU, MAÇA BAKAN KALMADI!
""")

_long("laugh", 92, "laugh", "comic", """
c BİR LAF ATILDI, EKİP KOPTU, MAÇ BOYU KİMSE OYNAYAMADI!
c {c} İLE OYNAYACAKTIM, GÜLMEKTEN TUŞLARI GÖRMEDİM!
c BU EKİPLE DÜZGÜN MAÇ ÇIKMAZ, GÜLMEKTEN NEFES ALAMADIK!
""")

_long("death", 70, "death", "death", """
t {c} İLE NEREDEN VURDUKLARINI GÖRMEDEN ÖLDÜM, BU NASIL OYUN?!
t {c} İLE HER DALIŞIN SONU MEZAR, BİRİ BENİ DURDURSUN! | +deaths_two
c ÖLDÜM, KALKTIM, YİNE ÖLDÜM, TAKIM BENİ BİR KERE KURTARSIN! | +deaths_two
""")

_long("general", 1, "", "talk", """
c BU LOBİDE NORMAL İNSAN YOK, MAÇ BAŞTAN SONA KAOS!
p {c} İLE MAÇA GİRDİM, KORKMASI GEREKEN KARŞI TAKIMDI!
t BU OYUN BENDE SİNİR BIRAKMADI, YİNE DE BİR MAÇ DAHA!
p {c} SEÇTİM, LOBİDE RAHAT YOK, BAŞTAN SONA SAVAŞ!
c HERKES AYRI DERTTE, BİR MAÇ BÖYLE OYNANMAZ ARTIK!
t BU TAKIMLA OYNAMAK AYRI BİR SAVAŞ, GELİN SİZ GÖRÜN!
""")

# ===================================================================== the hook on the picture (3-5 words)

_hook("penta", "penta", "penta", """
SAY BAKALIM, KAÇ KİŞİ ÖLDÜ
BEŞİ DE BURADA BİTTİ
{c} İLE BEŞTE BEŞ
PENTAYI İZLE, SONRA KONUŞ
""")
_hook("penta_loss", "penta loss", "sad", """
PENTA ATTIM, YİNE KAYBETTİK
BEŞ KİŞİ BİLE YETMEDİ
""")
_hook("good_loss", "good multi loss", "sad", """
BEN KESTİM, TAKIM VERDİ
""")
_hook("quadra", "quadra", "power", """
BEŞİNCİ NEREYE KAÇTI
{c} DÖRDÜNÜ DE BİÇTİ
PENTAMI KİM YEDİ
DÖRT KİŞİ, TEK KATLİAM
""")
_hook("triple", "triple", "power", """
ÜÇÜ DE BURADA ÖLÜYOR
{c} ÜÇÜNÜ DE EZDİ
ÜÇ KİŞİYE TEK DALDIM
""")
_hook("multi", "multi", "power", """
{c} YASAKLANSIN ARTIK
KİMSE KAÇAMADI, HEPSİ GÖMÜLDÜ
""")
_hook("double", "double", "power", """
İKİSİ DE BİRAZDAN YOK
{c} İKİSİNİ DE YEDİ
İKİYE KARŞI TEK YETERİM
""")
_hook("solo", "solo", "power", """
TEKE TEKTE ACIMAM YOK
1v1 İSTEYEN PİŞMAN
{c} BİRE BİR AFFETMEZ
""")
_hook("ace", "ace", "power", """
RAKİP TAKIM BİRAZDAN YOK
BEŞİ DE GÖMÜLÜYOR, İZLE
{c} VE EKİP KUDURDU
KARŞIDA KİMSE KALMADI
""")
_hook("ace_win", "ace win_now", "win", """
SON KAVGA, SONRA NEXUS
HEPSİ ÖLDÜ, MAÇ BİTTİ
""")
_hook("ace_baron", "ace ace_then_baron", "power", """
ÖNCE TAKIM, SONRA BARON
RAKİP YOK, BARON BİZİM
""")
_hook("shutdown", "shutdown", "gold", """
SERİSİ TAM BURADA BİTİYOR
ŞİŞMİŞ ADAM PATLIYOR
{c} ÖDÜLÜ KAPTI GİTTİ
""")
_hook("first_blood", "first_blood", "power", """
İLK KAN TAM BURADA
{c} İLK KANI DÖKTÜ
ADAM DAHA ISINMADI, ÖLDÜ
""")
_hook("baron", "baron", "power", """
BARONU BÖYLE EZERLER
MOR GÜÇ GELİYOR, KAÇIN
KOCA BARONU DEVİRDİK
""")
_hook("dragon", "dragon", "dragon", """
EJDER KİMİN, İZLE GÖR
EJDERE ÇÖKTÜK, KİMSE GELEMEDİ | -ace
EJDERİ KESTİK, SIRA SİZDE
""")
_hook("baron_steal", "baron_steal", "steal", """
BARONU NASIL KAPTIK, BAK
ONLAR KESİYOR, BİZ ALIYORUZ
BARONU ELLERİNDEN ALDIK
""")
_hook("dragon_steal", "dragon_steal", "steal", """
EJDERİ TAM BURADA ÇALDIK
KESEN ONLAR, ALAN BİZ
RAKİP ORMANCI BURADA YIKILIYOR
""")
_hook("comeback", "comeback win", "win", """
BU MAÇ BURADAN DÖNDÜ
GERİDEYDİK, HEPSİNİ GÖMDÜK
""")
_hook("win", "win_now", "win", """
NEXUS BURADA YIKILIYOR
MAÇI BÖYLE BİTİRDİK
RAKİBİN FİŞİ BURADA ÇEKİLİYOR
""")
_hook("loss", "loss_now", "sad", """
BU MAÇI NASIL VERDİK
KAYBETTİK, SUÇLU ARANIYOR
NEXUS GİDİYOR, KİMSE YOK
""")
_hook("tower", "tower", "tower", """
KULE ALTINA DALIYORUM, İZLE
KULE BİLE KURTARAMADI ONU | +kill
KULEYE NİYE DALDIM BEN | +death
""")
_hook("tower_shot", "cue_tower_shot", "tower", """
KULE YİNE BENİ SEÇTİ
KULE NEDEN BENİ DÖVÜYOR
""")
_hook("kill_death", "kill kills_then_death", "death", """
GİDERKEN BİRİNİ GÖTÜRDÜM
KESTİM, SONRA BENİ KESTİLER
ALDIM, SONRA BEN DÜŞTÜM
""")
_hook("multi_death", "multi kills_then_death", "death", """
DURMAYI BİLMEDİM, ÖLDÜM
BİR TANE DAHA DERKEN ÖLDÜM
KUDURDUM, SONRA BENİ GÖMDÜLER
""")
_hook("died_took", "death took_after", "power", """
BEN ÖLDÜM, EKİP ALDI
ÖLÜMÜM BOŞA GİTMEDİ
""")
_hook("death", "death", "death", """
BURADA ÖLDÜĞÜME İNANAMIYORUM
{e} BENİ BÖYLE YEDİ
{e} BENİ YİNE BULDU | +nemesis_again
NEREDEN VURDULAR BENİ
BU NASIL HASAR, ÖLDÜM
{c} BİR ANDA ERİDİ
TAKIM NEREDEYDİ, SORUYORUM
AV BEN OLDUM
""")
_hook("escape", "escape", "run", """
HEPSİ PEŞİMDE, ÖLMÜYORUM
ÖLDÜM SANDINIZ, ÖLMEDİM
KIL PAYI KURTULDUM
""")
_hook("ally_multi", "ally_multi", "power", """
{a} HEPSİNİ BİÇİYOR
{a} BUGÜN DURMUYOR
BANA ADAM KALMADI | -kill
""")
_hook("enemy_multi", "enemy_multi", "sad", """
{x} HEPİMİZİ YEDİ
BU ADAMI KİM BESLEDİ
""")
_hook("enemy_ace", "ace_enemy", "sad", """
HEPİMİZ BURADA GÖMÜLDÜK
TAKIMA BAK, HEPSİ YERDE
""")
_hook("baron_lost", "baron_enemy", "sad", """
BARONU KİM VERDİ, KONUŞSUN
BARON GİDERKEN KİM UYUDU
""")
_hook("kill", "kill", "power", """
{r} TAM BURADA BİTTİ
TEK YEDİ, HABERİ YOK
KIPIRDAYANI BİÇERİM
KAÇACAK YERİ YOKTU
{c} ADAMI SİLDİ GEÇTİ
""")
_hook("fight", "fight", "power", """
HERKES BİRBİRİNE GİRDİ
{c} SAVAŞIN TAM ORTASINDA
KİM KİME VURUYOR BELİRSİZ
""")
_hook("no_ulti", "cue_no_ulti", "comic", """
ULTİ YOKMUŞ, YANDIM
ULTİM NEREDE BENİM
""")
_hook("sorry", "cue_sorry", "comic", """
BURAYI BATIRDIM, KIZMAYIN
HATA BENDE, SUSUN ARTIK
""")
_hook("mute", "cue_mute", "comic", """
ÇOK KONUŞTU, SUSTURDUM
MUTE YEDİN, KONUŞ BAKALIM
""")
_hook("sold", "cue_sold", "rage", """
TAKIM BENİ SATTI
BENİ TAM BURADA SATTILAR
""")
_hook("swarm", "cue_swarm", "shock", """
HEPSİ BİRDEN BANA GELDİ
BUNLAR KAÇ KİŞİ YA
""")
_hook("how_died", "cue_how_died", "death", """
BEN NASIL ÖLDÜM ŞİMDİ
KİM VURDU, GÖREN YOK
""")
_hook("dodge", "cue_dodge", "run", """
BENİ VURAMAZLAR, İZLE
KOMBOSU BOŞA GİTTİ
""")
_hook("ulti_hit", "cue_ulti_hit", "power", """
BU ULTİYE İYİ BAKIN
ULTİ İNDİ, ORTALIK YIKILDI
""")
_hook("fear_steal", "cue_fear_steal", "shock", """
ÇALANI BURADA GÖMERİM
SAKIN ÇALDIRMAYIN ŞİMDİ
""")
_hook("no_no", "cue_no_no", "shock", """
HAYIR, HAYIR, SAKIN HAYIR
YAPMAYIN DEDİM, YAPTINIZ
""")
_hook("ff", "cue_ff", "comic", """
FF DİYEN SUSSUN ARTIK
FF YOK, SAVAŞ VAR | -win_now -loss_now
""")
_hook("bug", "cue_bug", "shock", """
BU OYUN RESMEN BOZUK
BUNUN ADI OYUN MU
""")
_hook("said_kill", "cue_said_kill", "power", """
SONUNDA BİR KILL GELDİ
""")
_hook("teleport", "cue_teleport", "shock", """
NEREDEN IŞINLANDI BU ADAM
""")
_hook("pray", "cue_pray", "shock", """
DUA EDİN, İŞ ZOR
""")
_hook("laugh", "laugh", "comic", """
GÜLMEKTEN ÖLÜYORUZ
SUSUN, OYNAYAMIYORUM ARTIK
EKİP KOPTU, MAÇ BEKLESİN
KAHKAHADAN OYUN DUYULMUYOR
{c} BEKLESİN, GÜLÜYORUZ
""")
_hook("argue", "argue", "rage", """
SES KANALI ŞU AN YANIYOR
KAVGA BİZİM TAKIMDA ÇIKTI
OYUNU BİLMEYEN KONUŞMASIN
BU TAKIMLA SABRIM BİTTİ
RAKİP DEĞİL, BİZİM TAKIM
""")
_hook("surprise", "surprise", "shock", """
BU NASIL OLDU ŞİMDİ
NE OLDUĞUNU ANLAYAN YOK
OYUN BURADA KAFAYI YEDİ
OHA, BUNU KİM YAPTI
NE GÖRDÜM BEN ŞİMDİ
BEYNİM BİR DURDU
""")
_hook("scream", "scream", "shock", """
SESİ KISIN, BAĞIRIYORUM
EVİ BURADA İNLETTİM
KULAKLIK TAKAN YANDI
""")
_hook("talk", "talk", "talk", """
OYUN OYNUYORUZ GÜYA
MAÇ VAR, BAKAN YOK
BOŞ YAPMAYIN, OYNAYIN
ŞU MUHABBETE BAKIN
KAFALAR BAMBAŞKA YERDE
ODAKLANIN, MAÇ VAR MAÇ
{c} SUSTU, BİZ SUSMADIK
LAF BİTSE OYNAYACAĞIZ
BU EKİP HİÇ SUSMAZ
""")
_hook("topic_food", "talk topic_food", "talk", """
MAÇTA YEMEK KONUŞULMAZ
""")
_hook("topic_money", "talk topic_money", "talk", """
KONU YİNE PARA OLDU
""")
_hook("topic_school", "talk topic_school", "talk", """
DERS DEĞİL, MAÇ BU
""")
_hook("topic_sleep", "talk topic_sleep", "talk", """
UYKUYU BIRAK, MAÇA BAK
""")
_hook("topic_patch", "talk topic_patch", "rage", """
BU YAMA OYUNU BOZDU
""")
_hook("topic_team", "talk argue topic_team", "rage", """
BU TAKIMI KİM KURDU
""")
_hook("carried", "win carried", "win", """
HİÇBİR ŞEY YAPMADIM, KAZANDIK | -kill -baron_mine -dragon_mine
""")
_hook("clutch", "clutch shooter", "power", """
SON ADAM BENİM, İZLE | -death
TAKIM YERDE, SIRA BENDE | -death
{c} TEK, RAKİP KALABALIK
""")
_hook("fps_multi", "fps_multi shooter", "aim", """
{n} KİŞİ BURADA ÖLÜYOR
GELENİ BURADA BİÇTİM
""")
_hook("headshot", "headshot shooter", "aim", """
KAFASINI GÖRDÜM, BİTTİ
KAFAYI ÇIKARAN GİDER
""")
_hook("defense", "defense shooter", "guard", """
BURAYA GİREN ÇIKAMAZ
BU HATTI KİMSE GEÇEMEZ
""")
_hook("extract", "extract shooter", "run", """
ÇIKIŞI BÖYLE ALDIM | -death
GANİMET BENDE, KOVALAYIN | -death
""")
_hook("extract_fail", "extract_fail shooter", "sad", """
HER ŞEYİM BURADA GİTTİ
ÇIKIŞA KALMIŞTI, YANDIM
""")
_hook("revive", "revive shooter", "power", """
ADAMI MEZARDAN KALDIRDIM
""")
_hook("general", "", "talk", """
BU LOBİ NORMAL DEĞİL
KORKAN ŞİMDİ ÇIKSIN
{c} BENDE, SÖZ BENDE
SİNİR KALMADI BENDE ARTIK
BU OYUN İNSANI BİTİRİR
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
Karşı takımın beşi de gri ekrana baktı. Harita bir anda bize kaldı!
""")
_desc("shutdown", "shutdown", """
{c} ile seri yapan rakibi indirdim, ödülü bana kaldı. Bu altınlar iyi günler için!
Üstünde ödül taşıyan rakip geldi, ödülü bana bıraktı. Teşekkürler, yine beklerim!
""")
_desc("fb_death", "first_blood kills_then_death", """
{c} ile ilk kanı aldım, çok geçmeden ben de düştüm. Sevincim iki saniye sürdü!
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
{c} ile birini aldım, hemen ardından ben de düştüm. En azından tek gitmedim!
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
Öldüm derken sıyrılıp çıktım. Peşimdekiler hâlâ beni arıyor!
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
Destek beklerken satışa geldik. Beni satan hâlâ konuşuyor!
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
{c} ile bir adım yana kaydım, yetenek boşa gitti. Beni vurmak o kadar kolay değil!
Yetenek geldi, ben orada yoktum. Temiz bir sıyrılış oldu!
""")
_desc("ulti_hit", "cue_ulti_hit", """
{c} ile ultiyi tam yerine bıraktım. Gerisini konuşmaya gerek yok!
Bir ulti attım, ortalık yıkıldı. Bu ultiye laf edeni dinlemem!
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
Bir kişiye bakmaya gittik, haritanın yarısı oraya geldi. Kim kime vuruyor, ben de anlamadım!
""")
_desc("laugh", "laugh", """
Ciddi oynayacaktık, bir laf her şeyi bitirdi. Gülmekten oyuna dönemedik!
{c} ile oynuyordum, ekip beni güldürdü, tuşları karıştırdım. Bu ses kanalı kapatılsın!
Oyun bir yana, kahkaha bir yana. Bu ekiple ciddiyet iki saniye sürüyor!
Gülmekten karnıma ağrı girdi. Oyun oynamaya sonra devam ederiz!
{c} ekranda, biz kahkahadayız. Bu ekiple düzgün maç bitmez!
""")
_desc("argue", "argue", """
Rakibi bıraktık, kendi aramızda hesaplaştık. Rakip bizi izleyip bekledi!
{c} ile oynarken bir yandan da takıma laf yetiştirdim. Sabrım bir yere kadarmış!
Konuşarak çözeriz dedik, sesler biraz daha yükseldi. Herkes haklı, kimse hatalı değil!
""")
_desc("surprise", "surprise", """
Gözümle gördüm, yine de inanmadım. Bu sahnenin tekrarını ben de izledim!
{c} ile artık hiçbir şeye şaşırmam diyordum. Bu sahne beni haksız çıkardı!
Olmaz dediğim şey ekranda oldu. Ağzım bir süre açık kaldı!
""")
_desc("scream", "scream", """
Sakin başladım, bağırarak bitirdim. Kulaklıkla izleyen sesi kıssın!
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
Maç bir yanda, muhabbet bir yanda. Oyuna bakan kimse kalmadı!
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
Klasörü karıştırırken karşıma çıktı. Maçtan kısa bir an, gerisi kaos!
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
{m}. dakikada iki kişiyi peş peşe indirdim, koridor bana kaldı. | +double +minute
İki kişiyi peş peşe indirdiğim kavga maçın en sert anlarından biriydi. | +double
Seri yapan rakibi indirip ödülünü de aldım. | +shutdown
Maçı {k} kill, {d} ölüm ve {as} asist ile kapattım. | +scored
""", fmt="long", kind="story")
_block("team", 0, "", "talk", """
Takım kavgalarında karşı tarafı {ac} kez komple yere serdik. | +aces_two
Bir takım kavgasında karşı tarafın beşi de yere düştü, harita bize kaldı. | +ace
Karşı takımın uğraştığı baronu ellerinden aldık, asıl keyif oradaydı. | +baron_steal
Karşı takımın kestiği ejderi son vuruşla biz aldık. | +dragon_steal
Baronu da biz aldık, sonrasında kulelere daha rahat yürüdük. | +baron
Haritada {dr} ejder topladık, çukura kimseyi sokmadık. | +dragons_two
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
BU HAREKETE LAF YOK
BUNA BİZ BİLE SUSTUK
""")
_hook("nice_try", "cue_nice_try", "comic", """
BU NUMARA BİZE SÖKMEZ
""")
_hook("carry", "cue_carry", "power", """
YÜK KİMİN SIRTINDA, BAK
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
