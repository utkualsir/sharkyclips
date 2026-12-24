"""The hand-written Turkish text bank of "My style" (1.2.124, the players' own language since 1.2.126): the local model
never writes a title.

HOW IT TALKS (the owner's rules, checked by test_style_bank.py). A title is what a player shouts into the microphone at
that moment, and it is one of three things:

  p  hard dominance     "KIPIRDAYAN ÖLÜR!"                       (kept in the data as "power")
  t  rage               "BU TAKIMLA MAÇ KAZANILMAZ!"             ("twist")
  c  chaos in the team  "HERKES BAĞIRIYOR, KİMSE OYNAMIYOR!"     ("comic")

Short (15-45 characters), one punch is enough. Never: a pun or a comparison from outside the game (police, rent, food,
office, cargo), a narrator's or a poet's sentence, a calm sentence (FORBIDDEN below). The champion comes first
({c} in at least 40 % of the lines about a play), the same verb in at most a quarter of a situation, the enemy spoken to
in at most a quarter, "DELİRECEĞİM / BIKTIM" once per situation and 12 times in the whole bank. Something you did not
do is never told as done; about the enemy a player may exaggerate ("KLAVYEYİ KIRDI").

WHAT IT MAY CLAIM. Every line says which proven facts it needs (titles/bankfacts.py finds them in the match data, on the
game screen, in the clip's words and in the creator's note) and which facts would make it wrong; titles/bankpick.py
picks, fills and formats. No names, links or sentences of any creator are in here.

A block: _block(key, rank, needs, mood, lines). `rank` = how strong the situation is (a combined one is always above
its parts). A line:  <p|t|c> <text> [| +fact -fact @mood]

  +fact   this line needs it too           -fact  never together with it          @mood  other emojis
  =       the owner asked for this sentence word for word: a guide's own examples don't rule it out
  {c} your champion   {e} who killed you   {r} whom you killed   {a} the ally with the multikill   {x} the enemy with it
  {n} kills in a row (shooters)   {v} "1v3"   {k} {d} kills / deaths of the match   {en} how often {e} got you

A line that says you came out alive ("ÇIKTIM", "HÂLÂ AYAKTAYIM", "SIRADAKİ GELSİN": bank.SURVIVED) is never used on a clip
with your death in it; the loader adds that by itself, anything it can't recognise carries -death.

Turkish endings: a name never carries one ("{c} İLE", "{e} GELDİ"), so every champion fits every line.
test_style_bank.py opens every line with several champions and checks spelling, length, form, claims and look-alikes.
"""

from __future__ import annotations

VERSION = 3

# what the owner threw out, as patterns on folded text (guidewrite.fold): no line of the bank may match one of them
FORBIDDEN = (
    # puns and comparisons from outside the game
    r"\bpolis\w*", r"\bpromosyon\w*", r"\bpiknik\w*", r"\bkapici\w*", r"\bfatura\w*", r"\bkira(?:s\w*|ci\w*|ya|lik\w*)?\b", r"\btapu\w*",
    r"\bkargo\w*", r"\bdilekce\w*", r"\bnakliye\w*", r"\bkomisyon\w*", r"\bindirim\w*", r"\bkampanya\w*", r"\bkdv\b", r"\bzam gel\w*",
    r"\bmaas\w*", r"\brandevu\w*", r"\bmesai\w*", r"\bsigorta\w*", r"\bmuze\w*", r"\bberber\w*", r"\bterzi\w*", r"\bhakem\w*",
    r"\bavukat\w*", r"\bmahkeme\w*", r"\bdugun\w*", r"\bhalay\w*", r"\bdavul\w*", r"\bfidye\w*", r"\bcorap\w*", r"\bmenajer\w*",
    r"\bsabika\w*", r"\bmisafir\w*", r"\bsozlesme\w*", r"\bpodcast\w*", r"\bparca basi\b", r"\bpara ustu\b", r"\bkumbara\w*",
    # tea and food
    r"\bcay(?:lar\w*|im\w*)?\b", r"\bkahve\w*", r"\bsofra\w*", r"\bbufe\w*", r"\bikram\w*", r"\blokma\w*", r"\bgeyik sahane\b",
    # a narrator, a poet
    r"\broman\w*", r"\bsahidi\w*", r"\bimza\w*", r"\bhavasi degisti\b", r"\bfragman\w*", r"\bneseyi\b|\bnesemiz\b", r"\bkader\w*",
    r"\bazrail\w*", r"\btesaduf\w*",
    # calm
    r"\bsohbet edelim\b", r"\brahat rahat\b", r"\bkeyfim\w*", r"\bkeyfine\b", r"\bsusmak altin\w*", r"\bbuyurun\b", r"\bkusura bak\w*",
)

BLOCKS: list[dict] = []


def _block(key: str, rank: int, needs: str, mood: str, lines: str, fmt: str = "short", kind: str = "title") -> None:
    BLOCKS.append({"key": key, "rank": rank, "needs": needs.split(), "mood": mood, "fmt": fmt, "kind": kind,
                   "lines": [ln.strip() for ln in lines.strip().splitlines() if ln.strip()]})


# emoji pairs per mood (the guide decides how many are used)
EMOJIS = {
    "power": ["🔥😱", "⚔️🔥", "💥😎", "👑🔥", "😈🔥", "⚡💥"],
    "penta": ["👑🔥", "🔥😱", "💥👑", "⚔️👑"],
    "win": ["🏆🔥", "🏆😎", "👑🏆", "💪🏆"],
    "sad": ["😭💔", "💀😭", "💔😩", "😩💀"],
    "death": ["💀😭", "👻💀", "💀😅", "🪦😵"],
    "comic": ["😂💀", "🤣🔥", "😂🙈", "🤡😂", "😅🤣"],
    "shock": ["😱👀", "🤯😱", "👀🔥", "😳🤯"],
    "rage": ["😤🔥", "😡💥", "😤💀", "🤬😤"],
    "steal": ["😈👀", "🥷🔥", "😎👑", "🥷😈"],
    "dragon": ["🐉🔥", "🐲👑", "🐉😎", "🐲⚔️"],
    "gold": ["💰🔥", "💰😎", "🤑🔥", "👑💰"],
    "tower": ["🏰💥", "🏰😱", "🗼🔥", "🏰⚔️"],
    "run": ["🏃💨", "😅💨", "🏃😱", "💨😎"],
    "talk": ["😂🎙️", "🎙️👀", "😅🎧", "🎧😂"],
    "aim": ["🎯🔥", "🎯😱", "🔫😎", "🎯💥"],
    "guard": ["🛡️🔥", "🚫😤", "🛡️😎", "🧱💥"],
}


# ===================================================================== Shorts: one strong event

_block("penta", 100, "penta", "penta", """
p {c} İLE 1v9 ATIP PENTA ÇIKARDIM! | =
p TEK BAŞIMA 5 KİŞİYİ HARİTADAN SİLDİM! | =
p BEŞ KİŞİ GELDİNİZ, BEŞİNİZ DE ÖLDÜNÜZ!
p {c} PENTA ATTI, RAKİP OYUNU SİLDİ!
p {c} İLE BEŞİNİ DE TOPRAĞA GÖMDÜM!
p {c} KUDURDU, BEŞ KİŞİ YETMEDİ!
p PENTA ATTIM, KARŞIMDA ADAM KALMADI!
p {c} GELDİ, BEŞİ DE OYUNDAN SOĞUDU!
p BEŞİ BİRDEN GRİ EKRANDA, PENTA BENİM!
p BEŞİNİ DE BİÇTİM, BAŞKA TAKIM YOLLAYIN! | -death
p {c} İLE BEŞTE BEŞ, KAÇAN BİLE ÖLDÜ!
t PENTA ATTIM, HÂLÂ BANA NOOB DİYEN VAR MI?!
t BUGÜN BENİMLE KONUŞMAYIN, PENTA ATTIM!
c EKİP NEREDE?! PENTAYI TEK BAŞIMA ATTIM!
c TAKIM BAKTI, {c} BEŞİNİ DE KESTİ!
c {c} BEŞ KİŞİYİ YEDİ, EKİP SEYRETTİ!
""")

_block("quadra", 95, "quadra", "power", """
p {c} İLE DÖRT KİŞİYİ TEK KOMBODA GÖMDÜM! | =
p DÖRDÜNÜ PARÇALADIM, BEŞİNCİ NEREDE?!
t QUADRA ATTIM, PENTA KAÇTI, DELİRECEĞİM!
p {c} DÖRT KİŞİYİ HARİTADAN SİLDİ!
t {c} İLE QUADRA VAR, PENTAMI KİM YEDİ?!
p DÖRT KİŞİ YETMEDİ, DAHA YOK MU?!
p {c} İLE DÖRDÜNÜ YERİN DİBİNE SOKTUM!
p QUADRA ATTIM, BU LOBİ BANA KÜÇÜK!
t PENTAYA BİR KİŞİ KALA BU NASIL ŞANS?!
c DÖRDÜNÜ BEN KESTİM, SİZ NE YAPTINIZ?!
p {c} KARŞISINDA DÖRT KİŞİ DAYANAMADI!
p ACIMAK YOK, DÖRDÜ DE GRİ EKRANDA!
c QUADRA BENDE, SES KANALI HÂLÂ KONUŞUYOR!
p DÖRT KİŞİLİK KATLİAM, HEPSİ BENİM İŞİM!
t PENTA SANDIM, SAYDIM DÖRT ÇIKTI!
p {c} İLE QUADRA ATTIM, YAVAŞ GELİN! | -death
p {c} DÖRDÜNÜ DE SANİYEDE ERİTTİ!
""")

_block("triple", 80, "triple", "power", """
p {c} İLE 3 KİŞİYİ SANİYELER İÇİNDE ERİTTİM! | =
p ÜÇÜNÜZ BİRDEN GELİN, YİNE YETMEZ! | -death
p {c} DURMUYOR, ÜÇÜNÜ DE YERE SERDİ!
p {c} İLE ÜÇ KİŞİYİ TEK NEFESTE BİÇTİM!
p ÜÇ KİŞİYE TEK DALDIM, ÜÇÜ DE BİTTİ!
p TRIPLE ATTIM, KORİDOR ARTIK BENİM!
p {c} KAFA TUTTU, ÜÇÜNÜ DE EZDİ!
p ÜÇ KİŞİ YOLLADINIZ, ÜÇÜ DE GÖMÜLDÜ!
t ÜÇÜNÜ BEN KESTİM, TAKIM NEREDEYDİ?!
t ÜÇ KILL BENDE, BENİ BİR DE ELEŞTİRİN!
c {c} TAŞIYOR, SİZ SEYREDİN!
p {c} GELDİ, ÜÇ KİŞİNİN MAÇI BİTTİ!
p KAÇMAYA KALKTILAR, ÜÇÜ DE PARÇALANDI!
t ÜÇ KILL ALDIM, DÖRDÜNCÜ NEREYE KAÇTI?!
c BEN ÜÇÜNE GİRDİM, EKİP HARİTADA KAYIP!
p {c} İLE TRIPLE, KORKUDAN KAÇIŞIYORLAR!
""")

_block("multi", 78, "multi", "power", """
p {c} İLE KORİDORU DAĞITTIK, NEFES ALDIRMADIK! | +lol =
p {c} YASAKLANSIN, BU NE HASAR?!
p {c} İLE HEPSİNİ TOPRAĞA GÖMDÜM! | +good
p KIPIRDAYAN ÖLÜR!
p {c} İLE KATLİAM YAPTIM, DURDURAN YOK! | -death
p {c} AÇILDI, KAÇACAK YERİNİZ YOK!
p KOMBOYU BASTIM, ADAM YERİNDE YOK!
t TEŞEKKÜR YOK, KILL ÇALDIN VAR! ÇILDIRACAĞIM!
c SİZ FARM KASIN, ADAMLARI BEN KESERİM!
""")

_block("double", 60, "double", "power", """
p İKİ KİŞİYİ ERİTTİM, SIRADAKİ KİM?! | -death
p {c} İLE İKİSİNİ BİRDEN EZDİM!
p {c} TEKTİ, SİZ İKİYDİNİZ, YETMEDİ!
p İKİYE TEK GİRDİM, İKİSİ DE GÖMÜLDÜ!
p {c} İKİSİNE DE NEFES ALDIRMADI!
p DOUBLE ATTIM, DAHA YENİ ISINIYORUM! | -death
p İKİSİNE DE KLAVYE BIRAKTIRDIM!
p {c} İLE BİRİNE DALDIM, İKİSİNİ DE SİLDİM!
c BEN İKİSİNİ KESERKEN EKİP NEREDEYDİ?!
t DOUBLE BENDE, BANA LAF EDEN KİM?!
p {c} GELİNCE İKİSİ DE DONUP KALDI!
p YARDIMA GELDİ, O DA PARÇALANDI!
p İKİ KİŞİYİ ÜST ÜSTE TOPRAĞA VERDİM!
p {c} AFFETMEDİ, İKİSİ DE YERDE!
t TAKIMI BEN Mİ TAŞIYACAĞIM?! AL DOUBLE!
p {c} İLE İKİSİNİ AYNI YERE GÖMDÜM!
""")

_block("solo", 62, "solo", "power", """
p BENİMLE 1v1 ATMAYACAKSIN!
p {r} BİR DAHA KORİDORA GELEMEZ!
p {c} İLE 1v1 İSTEYEN PİŞMAN OLUR!
p BİRE BİRDE EZDİM, KLAVYEYİ BIRAKTI!
p {c} TEK ATTI, KORİDORUN SAHİBİ BELLİ!
p {r} TEK GELDİ, TEK YEDİ!
p TEKE TEKTE KARŞIMA ÇIKMA, SİLERİM! | -death
p {c} İLE ADAMI KORİDORDAN SÜRDÜM!
p {c} BİRE BİRDE KİMSEYİ TANIMIYOR!
p {c} GELDİ, {r} BİTTİ!
t HANİ BENDEN İYİYDİN?! TEKE TEK EZDİM!
p SOLO KILL ALDIM, ADAM OYUNDAN SOĞUDU!
c ORMANCI YOK, DESTEK YOK, KILL VAR!
t KORİDORDA YALNIZIM, YİNE BEN GÖMDÜM!
p {c} TEKE TEKTE ACIMADI, PARÇALADI!
p {c} İLE 1v1, {r} HARİTADAN SİLİNDİ!
""")

_block("ace", 85, "ace", "power", """
p BEŞİNİZİ DE GÖMDÜK, KALKAN VAR MI?!
p KATLİAM YAPTIK, RAKİPTE ADAM KALMADI!
p RAKİP TAKIM KOMPLE GRİ EKRANDA, FF GELİYOR! | =
p {c} İLE BEŞİNE BİRDEN MEZAR KAZDIK!
p {c} GİRDİ, KARŞI TAKIM DAĞILDI!
p ACE ATTIK, HARİTADA BİZDEN BAŞKASI YOK!
p {c} VE EKİP BEŞİNİ DE EZİP GEÇTİ!
p BEŞİ BİRDEN ÖLDÜ, OYUNU KAPATIN!
p {c} İLE KOMPLE TAKIMI SİLDİK!
p {c} İLE ACE, KLAVYELER HAVADA UÇUŞUYOR!
p KAVGA BİTTİ, KARŞI TAKIM KOMPLE GRİ EKRANDA!
p BEŞİNİ DE TOPLADIK, HARİTA SESSİZLİĞE GÖMÜLDÜ!
c KİM KİMİ KESTİ BİLMİYORUM, BEŞİ DE ÖLDÜ!
c {c} DALDI, EKİP KUDURDU, BEŞİ DE BİTTİ!
c HERKES ACE BENİM DİYOR, KAVGA ÇIKACAK!
p {c} İLE ACE, RAKİBE NEFES YOK!
p {c} KAVGAYI AÇTI, BEŞİ DE PARÇALANDI!
t BU KAVGADAN SONRA BANA KİM NOOB DİYEBİLİR?!
""")

_block("shutdown", 72, "shutdown", "gold", """
p SERİ YAPIP GEZİYORDU, TEK ATTIM!
p {c} İLE SERİSİNİ PARÇALADIM!
p DURDURULAMAZ DİYORLARDI, BEN DURDURDUM!
p {c} GELDİ, ŞİŞMİŞ ADAM PATLADI!
p KAFASINDA ÖDÜLLE GEZENİ GÖMDÜM!
p {c} İLE ŞİŞMİŞ ADAMI ERİTTİM!
p {c} YAKALADI, SERİ ORADA ÖLDÜ!
t BU ADAMI KİM BESLEDİ?! BEN TEMİZLEDİM!
p ALTIN BENDE, ADAM GRİ EKRANDA!
c SİZ BESLEDİNİZ, {c} İNDİRDİ!
p {c} İLE SHUTDOWN ALDIM, KASA DOLDU!
p HERKESİ EZEN ADAMI BEN EZDİM!
p {c} İLE EN BÜYÜK ÖDÜLÜ TOPRAĞA GÖMDÜM!
t ADAM ŞİŞMİŞ, KİMSE BAKMIYOR, BEN KESTİM!
p SHUTDOWN BENİM, HAVASI SÖNDÜ!
""")

_block("first_blood", 70, "first_blood", "power", """
p İLK KAN BENİM, RAKİP ŞİMDİDEN TİLT!
p {c} İLE İLK KANI DÖKTÜM, DEVAMI GELECEK! | -death
p DAHA MAÇ BAŞLAMADAN ADAMI SİLDİM!
p {c} İLK KANDA AFFETMEDİ!
p İLK KAN BENDE, KORKMAYA BAŞLAYIN!
p {c} MAÇI KANLA AÇTI, RAKİP DONDU!
p ISINMADAN GELDİ, İLK O ÖLDÜ!
p {c} GELDİ, ADAM MAÇA KÜSTÜ!
p MAÇIN İLK ÖLÜSÜ SİZDEN!
p {c} İLE İLK KAN, RAKİPTE MORAL SIFIR!
c İLK KAN BENİM, GERİSİNİ BATIRMAYIN!
p BAŞLAR BAŞLAMAZ BİRİNİ PARÇALADIM!
t İLK KANI BEN ALDIM, SİZ BARİ ÖLMEYİN!
p {c} YASAKLANSIN, İLK KAN ANINDA GELDİ!
p {c} İLE DAHA İLK KAVGADA BİRİNİ GÖMDÜM!
""")

_block("baron", 74, "baron", "power", """
p BARON BİZDE, KAÇACAK DELİK ARAYIN!
p {c} İLE BARONU PARÇALADIK!
p BARONU DEVİRDİK, KULELERİ DE GÖMERİZ!
p {c} BARONA DALDI, RAKİP BAKAKALDI! | +baron_mine
p BARON GÜCÜ BİZDE, KULELER YIKILACAK!
p {c} MOR GÜÇLE GELİYOR, KAÇIN! | -death
p BARONU ERİTTİK, HARİTA ARTIK BİZİM!
p {c} İLE BARONU ALDIK, FF ATIN ARTIK!
c BARONU ALDIK, HÂLÂ BİRBİRİMİZE BAĞIRIYORUZ! | +argue
p BARONU KESTİK, YAKLAŞAN DA ÖLÜR!
p {c} VURDU, KOCA BARON YIKILDI! | +baron_mine
p MOR MOR GELİYORUZ, HERKES GÖMÜLECEK!
t BARONU BİZ KESTİK, SAKIN MAÇI VERMEYİN!
p {c} İLE BARON, BU MAÇ BİTTİ SAYILIR! | -loss
p {c} İLE BARONUN KAFASINI EZDİK!
p BARON CEPTE, KAPINIZA DAYANIYORUZ!
""")

_block("dragon", 58, "dragon", "dragon", """
p EJDERİ ALDIK, YAKLAŞAN ÖLÜR!
p {c} İLE EJDERİ TEK KOMBODA ERİTTİK! | +dragon_mine
p EJDER BİZİM, ÇUKURA GİREN ÇIKAMAZ!
p {c} EJDERİ PARÇALADI, SIRA SİZDE! | +dragon_mine
p EJDERİ GÖZÜNÜZE BAKA BAKA ALDIK! | -ace
p {c} İLE ÇUKURU EZİP GEÇTİK! | +lol
p EJDER GİTTİ, RAKİP UZAKTAN BAKTI! | -ace
c EJDERE KİM BAKACAK DERKEN BİZ ALMIŞIZ!
p {c} GELDİ, EJDER KAÇACAK YER ARADI! | +dragon_mine
t EJDERİ ALDIK, SİZ HÂLÂ FARMDA MISINIZ?!
p {c} İLE EJDERİ ZORLA KOPARDIK!
c EJDER BİZİM, HÂLÂ KİM KESTİ KAVGASI VAR! | +argue
p {c} VARKEN EJDER BAŞKASINA GİTMEZ!
p {c} VURDU, EJDER YERE ÇAKILDI! | +dragon_mine
p EJDERİ DEVİRDİK, SONRAKİ DE BİZİM!
p EJDERİ KESTİK, HARİTAYI YAKACAĞIZ!
p {c} EJDERLE GELİYOR, RAKİP KAÇIYOR! | -death
""")

_block("baron_steal", 98, "baron_steal", "steal", """
p BARONU BURUNLARININ DİBİNDEN ÇALDIK! | -baron_steal_mine =
p BARONU BURUNLARININ DİBİNDEN ÇALDIM! | +baron_steal_mine =
p BARONU KESTİNİZ, BİZ ALDIK, AĞLAYIN!
p {c} İLE BARONU ÇALDIK, RAKİP YIKILDI!
p ONLAR KESTİ, {c} KAPTI! | +baron_steal_mine
p {c} DALDI, BARON TARAF DEĞİŞTİRDİ! | +baron_mine
p BARON GİTTİ, RAKİP BİRBİRİNE GİRDİ!
p {c} İLE SON SANİYEDE BARONU SÖKTÜK!
p KUTLAMAYA HAZIRLANDILAR, BARONU ÇALDIK!
p BARON ÇALMAK BU KADAR KOLAY MI?!
t BARONU ÇALDIM, HÂLÂ KONUŞAN VAR MI?! | +baron_steal_mine
c BARONU ÇALDIK, SES KANALI PATLADI! | +scream
p {c} SON VURUŞU ÇAKTI, BARON BİZDE! | +baron_steal_mine
p {c} İLE BARONA ÇÖKTÜK, HEPSİ BAKTI!
p TEK VURUŞTA KOCA BARON BİZE GEÇTİ!
p BELEŞ BARON! KESEN SİZ, ALAN BİZ!
p {c} YETİŞTİ, BARONU AĞIZLARINDAN ALDIK! | +baron_mine
""")

_block("dragon_steal", 90, "dragon_steal", "steal", """
p EJDERİ ÇALDIK, HAZMEDEMEYEN ÇIKSIN!
p EJDERİ ÇALDIK, RAKİP ORMANCI KLAVYEYİ KIRDI! | =
p {c} İLE EJDERİ AĞIZLARINDAN ALDIK!
p SİZ VURDUNUZ, EJDERİ BİZ ALDIK!
p {c} ÇUKURA DALDI, EJDERLE ÇIKTI! | -death +dragon_mine
p EJDER GİTTİ, RAKİP TİLT OLDU!
p {c} İLE EJDERİ ELLERİNDEN SÖKTÜK!
p BOŞUNA KESTİNİZ, EJDER BİZİM!
p {c} EJDERİ KAPTI, RAKİP ÇILDIRDI! | +dragon_steal_mine
p EJDER ÇALMAK BENİM İŞİM! | +dragon_steal_mine
p {c} İLE SON VURUŞ, EJDER BİZE GEÇTİ! | +dragon_steal_mine
t EJDERİ ÇALDIK, BUNU DA MI GÖRMEDİNİZ?!
p KAPTIK EJDERİ, HEPSİ PEŞİMİZE DÜŞTÜ! | -death
c {c} GİRDİ, ORTALIK KARIŞTI, EJDER BİZİM! | +dragon_mine
p SANİYE KALA EJDERİ ÇALDIK, YIKILDILAR!
""")

_block("tower", 50, "tower", "tower", """
p KULE DE SENİ KURTARAMAZ, ÖLECEKSİN! | +kill
t KULE ALTINDA ÖLDÜM, NE İŞİM VAR ORADA?! | +death
p KULE ALTINA DALDIK, HEPSİNİ SİLDİK! | +ace =
p {c} KULE ALTINDA BİLE ACIMADI! | +kill
p {c} İLE KULEYİ TAKMADIM, ADAMI GÖMDÜM! | +kill
p KULENE GÜVENDİN, YİNE ÖLDÜN! | +kill
p {c} KULEYE DALDI, ADAMI PARÇALADI! | +kill
t {c} İLE KULEYE GİRDİM, ÇIKAMADIM! | +death
c KULE ALTI DALIŞI KİMİN FİKRİYDİ?! | +death
t BİR KILL İÇİN KULEYE DALIP ÖLDÜM! | +death
p {c} KULEYE BAKMADAN DALDI!
p KULEYE RAĞMEN GİRDİM, KORKAN DÜŞÜNSÜN! | -death
c KULE ALTINDA KAVGA, KİM KİMİ KOVALIYOR?!
p {c} İLE KULEYE DALDIK, HEPSİ BİTTİ! | +ace
p KULE VURDUKÇA BEN DE VURDUM! | -death
t KULEYE DALMAYI NE ZAMAN BIRAKACAĞIM?! | +death
p {c} İLE KULE ALTINDA NEFES ALDIRMADIM! | +kill
""")

_block("tower_shot", 56, "cue_tower_shot", "tower", """
t KULE NEDEN HEP BENİ SEÇİYOR?!
t {c} KULEYE NE YAPTI?! BİRİ DURDURSUN!
t {c} İLE KULEDEN DAYAK YEDİM!
c TANK NEREDE?! KULEYİ YİNE BEN YEDİM!
p KULE İSTEDİĞİ KADAR VURSUN, GİTMİYORUM! | -death
t {c} YANIYOR, KULE HÂLÂ BANA VURUYOR!
""")

_block("death", 40, "death", "death", """
t NEREDEN GELDİ BU?! BİR ANDA ÖLDÜM!
t {e} BENİ TEK YEDİ, BU NE HASAR?!
t BU NASIL ÖLÜM?! FAREYİ FIRLATIRIM!
t YİNE {e}, YİNE BEN ÖLDÜM, BIKTIM! | +nemesis_again
t {c} İLE DALDIM, GRİ EKRANDA UYANDIM!
t {e} YASAKLANSIN, OYUN MU BU?!
c {c} ELİMDE ERİDİ, TAKIM NEREDE?!
t CANIM NEREYE GİTTİ?! TEK ATTILAR!
t {c} İLE SANİYEDE BUHAR OLDUM!
c BENİ KURTARAN YOK, GRİ EKRANDAYIM!
t {c} KAÇAMADI, NEFES BİLE ALDIRMADILAR!
c GRİ EKRANA TAŞINDIM ARTIK!
t {c} İLE BİR ADIM FAZLA, ANINDA GÖMDÜLER!
t BÖYLE HASAR OLMAZ, HARİTADAN SİLİNDİM!
t {c} GİTTİ, KİM NEREDEN VURDU?!
c {c} İLE ÖLDÜM, PING ATAN YOK MU?!
p ÖLDÜM AMA GERİ GELİP SİLECEĞİM! | -loss_now -win_now
p {e} BEKLESİN, GERİ GELİYORUM! | -loss_now -win_now
t {c} İLE YERE ÇAKILDIM, BU NE BE?!
c {c} PARAMPARÇA, BENİ KORUYAN YOK MU?!
""")

_block("kill", 45, "kill", "power", """
p {r} YANLIŞ KİŞİYE BULAŞTI!
p BANA KAFA TUTAN GRİ EKRANA BAKAR!
p {r} KAÇABİLECEĞİNİ SANDI, TEK YEDİ! | =
p {c} İLE TEK ATTIM, ADAM YOK OLDU!
p {c} GÖRÜNCE KAÇACAKSIN, YOKSA ÖLÜRSÜN!
p NEFES ALAMADAN GÖMDÜM!
p {c} İLE {r} AVLANDI!
p KAÇMASINA İZİN VERMEDİM, PARÇALADIM!
p {c} İLE ADAMI KLAVYEDEN SOĞUTTUM!
c BU KILL BENİM, ÇALDIN DEMEYİN!
p {c} KURT GİBİ, GELENİ İNDİRİYOR!
p KARŞIMA ÇIKTI, KLAVYEYİ BIRAKTI!
t ŞU ADAMI DA MI BEN KESECEĞİM?!
p {c} İLE BİRİNİ YERE ÇAKTIM!
p {c} İLE DOKUNDUM, ADAM ERİDİ!
p KİME BULAŞTIĞINI ÖLÜNCE ANLADI!
""")

_block("escape", 55, "escape", "run", """
p BENİ ÖLDÜREMEDİNİZ, GERİ GELİYORUM!
p {c} İLE ÖLMEDİM, ŞİMDİ SIRA SİZDE!
p HEPSİ PEŞİMDEYDİ, HİÇBİRİ YETMEDİ!
p {c} ÖLMÜYOR, BOŞUNA UĞRAŞMAYIN!
t YARDIM NEREDE?! TEK BAŞIMA KURTULDUM!
p {c} İLE ELLERİNDEN SIYRILDIM, ÇILDIRDILAR!
p CANIM BİTTİ, BEN BİTMEDİM!
p TEK VURUŞLUK CANLA HEPSİNE KAFA TUTTUM!
p {c} KAÇTI, RAKİP ARKASINDAN BAKTI!
t KALBİM DURUYORDU, AZ KALDI ÖLÜYORDUM!
p {c} İLE ÖLÜMLE DALGA GEÇTİM!
c BENİ KOVALARKEN BİRBİRLERİNİ EZDİLER!
p {c} CAN ÇEKİŞİYOR, YİNE YIKILMIYOR!
p PEŞİMİ BIRAKIN, ÖLMÜYORUM!
p KIL PAYI KURTULDUM, ŞİMDİ İNTİKAM!
""")

_block("fight", 58, "fight", "power", """
p ÖNÜME GELENİ BİÇTİM! | +kill
c HARİTA BİRBİRİNE GİRDİ, KİMSE KAÇMIYOR!
c {c} İLE SAVAŞIN ORTASINA DALDIM!
c HERKES HERKESE VURUYOR, KAÇAN ÖLÜR!
p {c} ORTALIĞI DAĞITTI! | +kill
c BİR KİŞİYE BAKMAYA GİTTİK, SAVAŞ ÇIKTI!
c {c} NEREDE, BEN NEREDEYİM?! NE BU?!
c HERKES AYNI YERDE, KATLİAM VAR!
p {c} İLE KAVGANIN İÇİNE DALIP BİÇTİM! | +kill
c KİM ÖLDÜ KİM KALDI, SAYAMIYORUM!
c HERKES KENDİNİ KURTARSIN, BURASI YANIYOR!
p KAVGA ÇIKARSA EN ÖNDE BEN VARIM!
c {c} DALDI, KIYAMET KOPTU!
c {c} GİRDİ, ORTALIK MEZARLIĞA DÖNDÜ!
t BU NASIL KAVGA?! EKRANDA YER KALMADI!
""")

_block("win", 66, "win_now", "win", """
p MAÇI ALDIK, RAKİBİN FİŞİNİ ÇEKTİK!
p {c} İLE NEXUS'U PARÇALADIK!
p NEXUS YERLE BİR, HEPSİNİ EZDİK!
c KAZANDIK, KİM TAŞIDI KAVGASI BAŞLASIN!
p {c} İLE RAKİBİ ÜSSÜNE GÖMDÜK!
p RAKİP DAĞILDI, MAÇ BİZİM!
p {c} VE EKİP NEFES ALDIRMADI, KAZANDIK!
p ZAFER BİZİM, AĞLAYAN ÇIKSIN!
t TAKIM KÖSTEK OLDU, YİNE KAZANDIM!
c HERKES BİRBİRİNE GİRDİ, YİNE KAZANDIK! | +argue
p {c} GELDİ, MAÇ ELLERİNDEN GİTTİ!
p NEXUS PATLADI, RAKİP KLAVYE KIRDI!
p KAYBEDEN KLAVYEYİ BIRAKSIN!
c {c} İLE KAZANDIRDIM, TEŞEKKÜR BEKLİYORUM! | +good
t KAZANDIK AMA BENDE SİNİR KALMADI!
p {c} İLE MAÇI SİLİP SÜPÜRDÜK!
p {c} İLE ZAFER GELDİ, RAKİP TUZ BUZ!
""")

_block("carried", 130, "win carried", "win", """
c HİÇBİR ŞEY YAPMADAN TAŞINDIM, BELEŞ LP! | +ranked -kill -baron_mine -dragon_mine =
c HİÇBİR ŞEY YAPMADAN TAŞINDIM, BELEŞ GALİBİYET! | -ranked -kill -baron_mine -dragon_mine =
c EKİP EZDİ, {c} SADECE TAŞINDI! | -kill -baron_mine -dragon_mine
c {c} İLE TAŞINMANIN KİTABINI YAZDIM! | -kill -baron_mine -dragon_mine
c SIFIR KATKI, TAM GALİBİYET, KIZMAYIN! | -kill -baron_mine -dragon_mine
c {c} UYUDU, TAKIM MAÇI KAZANDI! | -kill -baron_mine -dragon_mine
c BEN SEYRETTİM, EKİP RAKİBİ GÖMDÜ! | -kill -baron_mine -dragon_mine
c {c} İLE YATTIM, GALİBİYET AYAĞIMA GELDİ! | -kill -baron_mine -dragon_mine
""")

_block("loss", 64, "loss_now", "sad", """
t BU TAKIMLA MAÇ KAZANILMAZ!
t TAKIM SAĞ OLSUN, BEDAVA MAÇI VERDİK! | =
t BU MAÇ NASIL KAYBEDİLİR?! SİNİR KRİZİ! | =
t {c} İLE UĞRAŞTIM, TAKIM MAÇI HEDİYE ETTİ!
c KAYBETTİK, SUÇLU KİM?! HERKES!
t {c} YETMEDİ, BU TAKIM TAŞINMAZ!
t NEXUS GİTTİ, KİMSE Mİ GÖRMEDİ?!
t {c} İLE BİLE KURTARAMADIM, REZİLLİK!
c MAÇI VERDİK, SES KANALI BİRBİRİNE GİRDİ! | +argue
p KAYBETTİK, RÖVANŞTA HEPSİNİ GÖMERİZ!
t {c} İLE KAYBETTİM, LP ÇÖPE GİTTİ! | +ranked
t KAZANILACAK MAÇI ELİMİZLE VERDİK!
t {c} ÇIRPINDI, TAKIM İZLEDİ, KAYBETTİK!
t BENİ BU TAKIMA KİM VERDİ?! KAYBETTİK!
c FF ATMAYALIM DEDİNİZ, ALIN KAYBETTİK! | +cue_no_ff
p {c} GERİ GELECEK, BU HESAP KAPANMADI!
t {c} İLE NEXUS'U BİLE KORUYAMADIK!
""")

_block("comeback", 88, "comeback win", "win", """
p GERİDEN GELİP MAÇI SÖKE SÖKE ALDIK! | =
p GERİDEN GELİP RAKİBE FF VERDİRDİK! | +enemy_ff =
p KAZANDIK SANDINIZ, MAÇI ELİNİZDEN ALDIK!
p MAÇ BİTTİ DİYORDUK, GERİDEN GELİP ALDIK!
p {c} İLE BİTMİŞ MAÇI ÇEVİRDİK!
p {c} VARKEN MAÇ BİTMEZ, GERİ ALDIK!
t FF DİYENLER NEREDE?! MAÇI ÇEVİRDİK! | +cue_ff
p ÖLÜ MAÇI MEZARDAN ÇIKARDIK!
p {c} DİRİLDİ, RAKİP YIKILDI!
p ERKEN SEVİNDİLER, SONRA GÖMDÜK!
p {c} İLE GERİDEN GELİP HEPSİNİ EZDİK!
c TAKIM DAĞILMIŞTI, SONRA ÜSLERİNİ DAĞITTIK!
t BU MAÇ DÖNMEZ DEDİNİZ, DÖNDÜ!
p {c} TUTTU, GİDEN MAÇI GERİ GETİRDİ!
p FARKI KAPATTIK, RAKİP ÇÖKTÜ!
p {c} İLE HEVESLERİNİ KURSAKLARINDA BIRAKTIK!
p {c} İLE MAÇI TERSİNE DÖNDÜRDÜK, DAĞILDILAR!
""")

# ===================================================================== Shorts: how it felt (said / heard in the clip)

_block("argue", 36, "argue", "rage", """
c TAKIM İÇİ SAVAŞ ÇIKTI, RAKİP İZLİYOR!
c HERKES BAĞIRIYOR, KİMSE OYNAMIYOR!
t OYUNU BİLMİYORSUN, BARİ SUS!
c RAKİBE GEREK YOK, BİZ BİZİ YERİZ!
t {c} OYNUYORUM, TAKIM BENİ ÇILDIRTIYOR!
t BU TAKIMLA SINANIYORUM!
t {c} İLE SABRETTİM, BİR YERE KADARMIŞ!
c SES KANALI SAVAŞ ALANI!
t KİM BU ADAMI TAKIMA ALDI?!
t {c} İLE BİR YANDAN TAKIMLA KAVGADAYIM!
t SUÇ BENDE DEĞİL, SİZ OYNAMAYI BİLMİYORSUNUZ!
c HERKES SUÇLU ARIYOR, MAÇ ELDEN GİDİYOR! | -win -win_now
t BENİ SUÇLAYAN KENDİ SKORUNA BAKSIN!
c RAKİBİ BIRAKIN, ÖNCE BİZ KAPIŞALIM!
t NE YAPIYORSUNUZ SİZ?! OYUN MU BU?!
c {c} BİLE BU TAKIMDAN KAÇAR!
t YETER ARTIK, BİRİ BU TAKIMI SUSTURSUN!
p BANA LAF EDENİ OYUNDAN SOĞUTURUM!
c {c} RAKİPLE Mİ TAKIMLA MI SAVAŞIYOR?!
""")

_block("laugh", 38, "laugh", "comic", """
c GÜLMEKTEN TUŞLARA BASAMIYORUM!
c GÜLMEKTEN YERE YATTIK!
c BU EKİP BENİ ÖLDÜRECEK, NEFES ALAMIYORUM!
c {c} OYNUYORUM GÜYA, GÜLMEKTEN ÖLÜYORUM!
c KARNIM AĞRIDI, SUSUN ARTIK!
c NE DEDİN SEN?! MAÇ BİTTİ BENİM İÇİN!
c {c} İLE DÜZGÜN MAÇ OYNATMIYORLAR!
t GÜLDÜRMEYİN, ADAMLAR GELİYOR!
c EKİP KOPTU, RAKİP BİZİ BEKLİYOR!
c GÖZÜMDEN YAŞ GELDİ, HARİTAYI GÖRMÜYORUM!
c {c} DURDU, BEN GÜLMEKTEN YERDEYİM!
c BU NASIL LAF?! OYUNU UNUTTUM!
p GÜLERKEN BİLE SİZİ EZERİZ!
c SES KANALI KOPTU, MAÇ UMURUMUZDA DEĞİL!
c {c} İLE KRİZE GİRDİM, TUŞLAR KARIŞTI!
c KAHKAHADAN OYUNU DUYMUYORUM!
c {c} OYNAMAZ OLDU, HERKES KOPUYOR!
""")

_block("surprise", 34, "surprise", "shock", """
c BU DA NE?! OYUN KAFAYI YEMİŞ!
t NASIL YA?! BU OLAMAZ!
t {c} İLE BÖYLE BİR ŞEY GÖRMEDİM!
t GÖZÜMÜN ÖNÜNDE OLDU, HÂLÂ ANLAMADIM!
c NE OLUYOR ORADA?! BİRİ ANLATSIN!
t ŞAKA MISINIZ?! BU NASIL İŞ?!
c {c} DONDU, BEN DONDUM, NE OLDU?!
t OHA, BUNU HANGİ AKIL YAPTI?!
t BU OYUNUN MANTIĞI ÇÖKTÜ!
t {c} İLE EKRANA BAKAKALDIM, BU NEYDİ?!
c BİR SANİYEDE ORTALIK KARIŞTI!
t İMKÂNSIZ DEDİĞİM ŞEY OLDU!
t KİMSE BANA BUNU AÇIKLAYAMAZ!
t HAYATIMDA BÖYLE SAÇMALIK GÖRMEDİM!
t {c} BİLE BUNA İNANMADI!
t DUR BİR DAKİKA, BU NE?!
""")

_block("scream", 30, "scream", "shock", """
t EVİ AYAĞA KALDIRDIM, SESİM GİTTİ!
c KULAKLIĞI ÇIKARIN, BAĞIRIYORUM!
t {c} YÜZÜNDEN SESİM KISILDI!
t BAĞIRMADAN OYNANMIYOR BU OYUN!
c {c} İLE ÇIĞLIK ATTIM, EKİP SAĞIR OLDU!
p SESİMDEN KORKUN, GELİYORUM!
c MİKROFON PATLADI, BEN HÂLÂ BAĞIRIYORUM!
t {c} OYNARKEN SAKİN KALAMIYORUM!
c BU ÇIĞLIĞI RAKİP BİLE DUYDU!
t CİĞERİM SÖKÜLDÜ, BU NE MAÇ?!
c {c} KUDURDU, BEN EVİ İNLETTİM!
t BAĞIRA BAĞIRA CANIM ÇIKTI!
c BOĞAZIM YIRTILDI, HÂLÂ BAĞIRIYORUM!
c HAYKIRMAKTAN NEFES KALMADI!
c {c} SAKİN, BEN KIYAMETİ KOPARDIM!
""")

_block("talk", 12, "talk", "talk", """
c MAÇTAYIZ BİZ, BU NASIL MUHABBET?!
c OYUN KİMSENİN UMURUNDA DEĞİL!
c RAKİP GELİYOR, BİZ HÂLÂ LAF YETİŞTİRİYORUZ!
c {c} OYNUYOR, BEN BOŞ YAPIYORUM!
t BU NE BOŞ MUHABBET, OYNASANIZA!
c {c} İLE MAÇTAYIM, AĞZIM DURMUYOR!
t ODAKLANIN ARTIK, MAÇ ELDEN GİDİYOR! | -win -win_now -loss_now
c LAF ÇOK, OYUN SIFIR!
c {c} BİLE BU MUHABBETE DAYANAMAZ!
c TAKTİK YOK, PLAN YOK, BOŞ YAPMAK VAR!
t ŞU MAÇI BİR CİDDİYE ALIN!
c {c} İLE HARİTADAYIM, KAFAM BAŞKA YERDE!
c KONU NEREDEN NEREYE, MAÇ NEREDE?!
p HEM KONUŞUR HEM EZERİZ!
c {c} BEKLİYOR, LAF BİTMİYOR!
c MİKROFONU ALAN BIRAKMIYOR!
c BU MUHABBETİ DUYAN OYUNU SİLER!
c MAÇI UNUTTUK, LAFA DALDIK!
t YETER KONUŞTUĞUNUZ, BİRİ OYNASIN!
c {c} FARMDA, BEN LAFTAYIM! | +lol
c {c} BOŞA UĞRAŞIYOR, KİMSE OYNAMIYOR!
t {c} KAVGA ARIYOR, SİZ LAF ARIYORSUNUZ!
c {c} İLE OYNUYORUM GÜYA, DİNLEYEN KOPUYOR!
p {c} KONUŞA KONUŞA DA KESER!
c {c} KORİDORDA, MUHABBET ZIVANADAN ÇIKTI!
""")

# what the chat is about: only when the words prove it (bankfacts.TOPICS)
_block("topic_food", 33, "talk topic_food", "talk", """
c MAÇ ORTASINDA YEMEK Mİ KONUŞULUR?!
c {c} KAVGA PEŞİNDE, BUNLAR YEMEK PEŞİNDE!
t YEMEĞİ BIRAKIN, ÖLECEĞİZ BURADA! | -win_now
c {c} İLE MAÇTAYIM, AKLIMIZ HÂLÂ YEMEKTE!
""")
_block("topic_money", 33, "talk topic_money", "talk", """
c OYUNU BIRAKTIK, PARA KONUŞUYORUZ!
t PARA DERDİNİ BIRAK, HARİTAYA BAK!
c {c} ALTIN KASIYOR, BİZDE PARA KAVGASI! | +lol
c {c} İLE OYNUYORUM, KAFAMIZ PARADA!
""")
_block("topic_school", 33, "talk topic_school", "talk", """
t DERS KONUŞANI TAKIMDAN ATARIM!
c MAÇIN ORTASINDA OKUL DERDİ Mİ OLUR?!
c {c} SAVAŞIYOR, BİZ HÂLÂ OKULDAYIZ!
t OKULU KARIŞTIRMAYIN, MAÇ VAR MAÇ!
""")
_block("topic_sleep", 33, "talk topic_sleep", "talk", """
t UYKU MUYKU YOK, BİR MAÇ DAHA!
c {c} AYAKTA, BİZİM EKİP UYKU DERDİNDE! | -death
t UYUYACAKSAN ÇIK, MAÇ OYNUYORUZ!
c {c} İLE UYKUSUZ OYNAMAK BU KADAR!
""")
_block("topic_patch", 33, "talk topic_patch", "rage", """
t BU YAMAYI YAPAN OYUNU OYNAMIYOR!
p {c} NERF YESE DE SİZİ EZER!
t HER YAMADA OYUNU DAHA ÇOK BOZUYORLAR!
t {c} İÇİN BU YAMA TAM REZALET!
""")
_block("topic_team", 33, "talk argue topic_team", "rage", """
c BU TAKIM KONUŞULMAZ, DAĞITILIR!
t {c} BU TAKIMI NASIL TAŞISIN?!
t TAKIM MI BU?! HERKES AYRI TELDEN!
t {c} İLE YİNE TAKIM DERDİNDEYİM!
""")

# nothing is known about the clip: an attitude, never an event
_block("general", 1, "", "talk", """
t YOK ARTIK, BU NASIL OLDU?! | +surprise
c BU LOBİDE AKLI BAŞINDA KİMSE YOK!
p {c} BENDE, KORKMASI GEREKEN SİZSİNİZ!
t BU OYUN BENİ BİTİRECEK!
p KORKAN LOBİDEN ÇIKSIN!
p {c} SEÇTİM, SÖZ HAKKI BENDE!
t BENİ BU OYUNA KİM SOKTU?!
c TAKIM AYRI DERT, RAKİP AYRI DERT!
p {c} GÖRÜNCE LOBİ DAĞILIR!
t SAKİN MAÇ DİYE BİR ŞEY YOK!
t {c} OYNAYANIN SİNİRİ KALMAZ!
c BU OYUNU AKILLI ADAM OYNAMAZ!
p BU LOBİ BANA DAR GELİR!
c {c} İLE HUZUR YOK, KAOS VAR!
t KİMSE BANA SAKİN OL DEMESİN!
""")

# --------------------------------------------------------------------- things that were really said

_block("no_ulti", 56, "cue_no_ulti", "comic", """
t ULTİ YOK MU?! ŞAKA MI BU?!
t {c} ULTİSİZMİŞ, BEN NEYE GÜVENDİM?!
c {c} İLE ULTİSİZ KALDIM, YANDIK!
t BU ULTİ NE ZAMAN GELECEK?! ÇÜRÜDÜM!
p ULTİSİZ DE EZERİM, GELİN! | -death
t {c} ULTİSİ NEREDE?! BASIYORUM, YOK!
""")

_block("sorry", 54, "cue_sorry", "comic", """
c HATA BENDE, BAĞIRMAYIN!
c PARDON DEDİK YA, UZATMAYIN!
t BU HATAYI NASIL YAPTIM?!
c {c} İLE BATIRDIM, KIZMAYIN!
c HER ŞEYİ BATIRDIM, PARDON!
t {c} MASUM, BATIRAN BENİM!
""")

_block("sold", 54, "cue_sold", "rage", """
t DUOM YİNE SATTI, SES KANALINDA KAVGA ÇIKTI! | +argue +cue_duo_sold =
t TAKIM YİNE SATTI, SES KANALINDA KAVGA ÇIKTI! | +argue -cue_duo_sold =
c BU TAKIM ADAM SATMAKTA BİR NUMARA!
t BENİ SATAN ADAMLA AYNI TAKIMDAYIM!
t SATIŞ YAPANI TAKIMDAN ATARIM!
c {c} İLE TEK KALDIM, HEPSİ SATTI!
t {c} YANIYOR, SİZ SATIP KAÇIYORSUNUZ!
p SATSANIZ DA EZERİM! | -death
""")

_block("mute", 55, "cue_mute", "comic", """
p KES SESİNİ, MUTE YEDİN!
p MUTE ATTIM, KONUŞ BAKALIM ŞİMDİ!
t KAFAM ŞİŞTİ, MUTE ATTIM GİTTİ!
c {c} İLE OYNUYORUM, GEVEZEYİ SUSTURDUM!
c LAFLA UĞRAŞAMAM, MUTE ATTIM!
p ÇOK KONUŞAN MUTE YER!
p {c} KONUŞMAZ, KONUŞANA MUTE ATAR!
""")

_block("swarm", 56, "cue_swarm", "shock", """
t HEPSİ ÜSTÜME GELİYOR, TAKIM NEREDE?!
t KAÇ KİŞİSİNİZ SİZ?! BİTMİYOR BUNLAR!
c BİR KİŞİ BEKLİYORDUM, SÜRÜ GELDİ!
p {c} TEK, KARŞISI SÜRÜ, YİNE DE GİRERİM! | -death
t {c} YALNIZ, BÜTÜN HARİTA ÜSTÜNDE!
p {c} İLE SÜRÜYE KARŞI TEK BAŞIMAYIM!
c HEPSİ PEŞİMDE, YARDIM EDEN YOK MU?!
""")

_block("how_died", 56, "cue_how_died", "death", """
t NASIL ÖLDÜM BEN?! KİM VURDU?!
t CANIM DOLUYDU, BİR ANDA YOK!
t {c} NASIL ÖLDÜ?! BİRİ AÇIKLASIN!
c KİMDEN YEDİM BİLMİYORUM, GRİ EKRANDAYIM!
t {c} TEK SANİYEDE GİTTİ, KİM YAPTI BUNU?!
t {c} İLE NE OLDUĞUNU GÖRMEDEN GİTTİM!
""")

_block("ff", 53, "cue_ff", "comic", """
t FF Mİ?! DAHA MAÇ BİTMEDİ! | -win_now -loss_now
t FF DİYEN OYUNU KAPATSIN!
c FF SESLERİ GELİYOR, TAKIM DAĞILDI! | -win_now
p FF YOK, HEPSİNİ GÖMECEĞİZ! | -win_now -loss_now
t {c} OYNUYORUM, FF NE DEMEK?!
p {c} VARKEN FF ATILMAZ!
""")

_block("dodge", 57, "cue_dodge", "run", """
p VURAMIYORSUNUZ, BOŞUNA DENEMEYİN! | -death
p {c} İLE HEPSİNİ BOŞA VURDURDUM!
p ADAM BASTI, BOŞLUĞU VURDU!
p {c} HAYALET GİBİ, VURAMIYORLAR!
p {c} BÜTÜN KOMBOYU BOŞA ÇIKARDI!
c RAKİBİN KOMBOSU ÇÖPE GİTTİ!
""")

_block("ulti_hit", 57, "cue_ulti_hit", "power", """
p ULTİYİ BASTIM, ORTALIK YIKILDI!
p {c} ULTİSİ GELDİ, KAÇAN KAÇTI!
p BU ULTİYİ ÇERÇEVELETİP ODAYA ASIYORUM!
p {c} İLE ULTİYİ ÇAKTIM, DAĞILDILAR!
p {c} ULTİYE BASTI, EKRAN KARARDI!
t BU ULTİYE DE LAF EDİN BAKALIM!
""")

_block("fear_steal", 55, "cue_fear_steal", "shock", """
t ÇALACAKLAR DİYE AKLIM ÇIKTI!
t ÇALDIRIRSANIZ OYUNU SİLERİM!
p YAKLAŞANI KESERİM, ÇALAMAZSINIZ!
p {c} İLE BAŞINDAYIM, ÇALANI GÖMERİM!
t {c} İLE TETİKTEYİM, HIRSIZ NEREDE?!
p {c} NÖBETTE, ÇALMAYA KALKAN ÖLÜR!
""")

_block("no_no", 50, "cue_no_no", "shock", """
t HAYIR HAYIR HAYIR! NE YAPTINIZ?!
t HAYIR DEDİM, KİM DİNLİYOR?!
t {c} İLE HAYIR DİYE DİYE BİTTİM!
c HAYIR! BUNU BANA YAPMAYIN!
t BU OLAMAZ, HAYIR, OLAMAZ!
c {c} GİTME, HAYIR, GERİ DÖN!
""")

_block("pray", 46, "cue_pray", "shock", """
c DUALAR BİTTİ, BİR TEK ŞANS KALDI!
t DUA ETMEKTEN OYNAYAMIYORUM!
c {c} İÇİN DUA EDİN, İŞ ZOR!
t TAKIMA GÜVENİM YOK, DUA EDİYORUM!
t BU TAKIMI ANCAK DUA KURTARIR!
c {c} İLE SON ÇARE DUA!
""")

_block("bug", 53, "cue_bug", "shock", """
t BU OYUN BOZUK, BANA KIZMAYIN!
t BUG YÜZÜNDEN YANDIM, BU NE REZALET?!
t {c} TAKILDI, OYUN BENİMLE DALGA GEÇİYOR!
t {c} ELİMDE BOZULDU, BU NE OYUN?!
c RAKİP YETMEDİ, OYUN DA BANA KARŞI!
t {c} İLE BUG YEDİM, SİNİRİM TAVAN!
""")

_block("teleport", 50, "cue_teleport", "shock", """
t BU TELEPORT NEREDEN ÇIKTI?!
t {c} BEKLEMİYORDU, ADAM IŞINLANDI!
p TELEPORT ATSINLAR, GELENİ GÖMERİZ! | -death
c HERKES IŞINLANIYOR, ORTALIK KARIŞTI!
p {c} KARŞISINA IŞINLANAN ÖLÜR! | -death
p {c} HEPİNİZE YETER, IŞINLANIN BAKALIM! | -death
""")

_block("said_kill", 56, "cue_said_kill", "power", """
p SONUNDA KILL GELDİ, ŞİMDİ YANDINIZ!
p {c} UYANDI, KILL GELDİ!
t BİR KILL İÇİN CANIMIZ ÇIKTI!
p {c} KANI GÖRDÜ, DURMASI ZOR!
c BİR KILL ALDIK, HERKES HAVAYA GİRDİ!
p {c} İLE KILL GELDİ, SERİ BAŞLIYOR! | -death
""")

# --------------------------------------------------------------------- the other side did it / a team mate did it

_block("baron_lost", 53, "baron_enemy", "sad", """
t BARONU VERDİK, HERKES UYUYOR MU?!
t {c} TEK BAŞINA NE YAPSIN?! BARON GİTTİ!
t BARON GİDİYOR, BİZİMKİLER FARM KASIYOR!
c BARONU HEDİYE ETTİK, BU TAKIM REZİL!
t {c} İLE YETİŞEMEDİK, BARON YANDI!
p BARONU ALDINIZ, MAÇI ALAMAZSINIZ! | -loss
t BEN ÖLDÜM DİYE BARON MU VERİLİR?! | +death
c {c} BURADA, BARON ORADA, KİM SUÇLU?!
p {c} İLE BU BARONUN HESABI SORULUR! | -loss_now
""")

_block("dragon_lost", 32, "dragon_enemy", "sad", """
t EJDERİ VERDİNİZ, GÖZÜNÜZ NEREDE?!
t {c} İLE EJDERİ KAÇIRDIK, BU NE UYKU?!
c EJDER GİTTİ, KİMSE ÜSTÜNE ALINMIYOR!
p EJDER SİZİN OLSUN, KELLENİZ BİZİM! | -loss
t BİR EJDERE DE Mİ SAHİP ÇIKAMADIK?!
t {c} KUDURACAK, EJDERİ DE VERDİK!
p {c} İLE SONRAKİ EJDERİ SÖKERİZ! | -loss_now
""")

_block("enemy_multi", 54, "enemy_multi", "sad", """
t {x} TAKIMI BİÇTİ, BUNU KİM BESLEDİ?!
t {x} YASAKLANSIN, HEPİMİZİ SİLDİ!
t {x} KARŞISINDA HEPİMİZ BİR ETMEDİK!
c BU {x} KİMİN ESERİ?! BANA BAKMAYIN!
t {c} YETMEDİ, {x} HEPSİNİ KESTİ!
t {c} GÖMÜLDÜ, {x} KUDURDU! | +death
c {c} BAKTI, {x} TAKIMI YEDİ! | -death
t {c} BİLE DURDURAMADI, {x} DOYMADI!
""")

_block("enemy_ace", 53, "ace_enemy", "sad", """
t BEŞİMİZ DE ÖLDÜK, BU NE REZİLLİK?!
t {c} DAHİL HEPİMİZ GÖMÜLDÜK!
c TOPTAN SİLİNDİK, KONUŞAN YOK!
t HEPİMİZ ÖLDÜK, BU KAVGAYI KİM AÇTI?!
t {c} İLE KAVGAYA GİRDİK, ACE YEDİK!
p ACE YEDİK AMA BU HESAP KAPANMADI! | -loss_now
c {c} YERDE, TAKIM YERDE, REZİL OLDUK!
""")

_block("ally_multi", 57, "ally_multi", "power", """
c {a} KUDURDU, BEN SADECE İZLEDİM! | -kill
c {a} HEPSİNİ KESTİ, BANA ADAM KALMADI! | -kill
p {a} DURMUYOR, RAKİP DAĞILDI!
p {c} VE {a} TAKIMI PARÇALADI! | +kill
c {a} TAŞIYOR, {c} TAŞINIYOR! | -kill
p BİZİM {a} KATLİAM YAPTI!
c {c} İLE {a} ARKASINDA TAŞINIYORUM! | -kill
p {a} GELDİ, RAKİBİN KLAVYESİ KIRILDI!
p {a} VE {c} VARKEN YAŞAMAK ZOR!
""")

# ===================================================================== Shorts: two proven things together

_block("good_loss", 200, "good loss", "sad", """
t BEN ÜÇ KİŞİ KESTİM, SİZ MAÇI VERDİNİZ! | +triple
t DAHA NE YAPABİLİRİM?! {c} İLE 1v9 AMA KAYBETTİK! | +multi =
t {c} İLE ÜÇ KİŞİ KESTİM, YİNE KAYBETTİK! | +triple
t PENTA ATTIM, YİNE DE KAYBETTİK! | +penta
t {c} PENTA ATTI, TAKIM ÇÖPE ATTI! | +penta
t QUADRA ATAN BENİM, KAYBEDEN YİNE BİZ! | +quadra
t {c} İLE DÖRT KİŞİ GÖMDÜM, MAÇ GİTTİ! | +quadra
t ACE ATTIK, MAÇI NASIL VERDİK?! | +ace
t {c} İLE ACE ATTIK, SONUÇ YİNE ÇÖP! | +ace
t BARONU ÇALDIK, YİNE KAYBETTİK! | +baron_steal
t EJDERİ ÇALDIK, KAYBETTİK, BU NASIL İŞ?! | +dragon_steal
t {c} SERİYİ BİTİRDİ, TAKIM MAÇI BİTİRDİ! | +shutdown
""")

_block("died_took", 190, "death took_after", "power", """
p BEN ÖLDÜM, EJDERİ YİNE DE SÖKTÜK! | +dragon_after
p {c} GİTTİ AMA EJDER BİZİM! | +dragon_after
c BEN GRİ EKRANDA, EKİP BARONU KESTİ! | +baron_after
p {c} ÖLDÜ, BARON BİZE KALDI! | +baron_after
p BENİ ALDINIZ, HEPİNİZ ÖLDÜNÜZ! | +ace_after
p {c} YERDE, BEŞİ DE YANINDA! | +ace_after
p BENİ ÖLDÜRENİ EKİP GÖMDÜ! | +avenged
p {c} ÖLDÜ, KATİLİ ANINDA SİLİNDİ! | +avenged
c BEN YERDEYİM, EKİP KATLİAMDA! | +ace_after
""")

_block("ace_baron", 230, "ace baron ace_then_baron", "power", """
p ACE ATTIK, BARONU DA BELEŞE ALDIK!
p {c} İLE BEŞİNİ GÖMDÜK, BARONU KESTİK!
p RAKİP GRİ EKRANDA, BARON BİZDE!
p {c} DURMADI: ÖNCE ACE, SONRA BARON! | +baron_mine +ace_mine
p HEPSİNİ SİLDİK, BARON ORTADA KALDI!
p {c} İLE BARONU DA YEDİK, MAÇ BİTTİ SAY! | -loss
p ACE BİZİM, BARON BİZİM, SIRA NEXUS'TA!
""")

_block("ace_dragon", 180, "ace dragon ace_then_dragon", "dragon", """
p BEŞİ DE ÖLDÜ, EJDER BELEŞ!
p {c} İLE ACE ATIP EJDERİ KESTİK!
p KARŞIDA ADAM YOK, EJDERİ DE ALDIK!
p {c} TEMİZLEDİ, EJDER SAHİPSİZ KALDI! | +ace_mine
p KATLİAM BİTTİ, SIRA EJDERDEYDİ!
p {c} İLE ÖNCE TAKIMI, SONRA EJDERİ EZDİK!
""")

_block("multi_death", 185, "multi kills_then_death", "death", """
t İKİSİNİ ALDIM, GAZA GELDİM, ÖLDÜM! | +double
c AÇGÖZLÜLÜK YAPTIM, BİR TANE DAHA DERKEN ÖLDÜM!
t {c} İLE ÜÇÜNÜ GÖMDÜM, SONRA BENİ GÖMDÜLER! | +triple
p {c} ÖLDÜ AMA İKİSİNİ DE GÖTÜRDÜ! | +double
p BENİ ALDINIZ AMA ÜÇÜNÜZ DE GİTTİNİZ! | +triple
t {c} İLE KUDURDUM, DURMAYI BİLEMEDİM!
t ÜÇ KİŞİ KESTİM, YARDIMA GELEN YOK MU?! | +triple
p ÖLDÜM AMA ARKAMDA ENKAZ VAR!
t {c} İLE İKİSİNİ SİLDİM, {e} BENİ SİLDİ! | +double
p {c} İLE DÖRT KİŞİYİ YANIMDA GÖTÜRDÜM! | +quadra
p {c} İLE PENTA ATTIM, SONRA ÖLDÜM, DEĞDİ! | +penta
""")

_block("kill_death", 150, "kill kills_then_death", "death", """
p {r} ÖLDÜ, BEN DE ÖLDÜM, DEĞDİ!
t {c} İLE KESTİM, {e} BENİ KESTİ!
p ÖLDÜM AMA TEK GİTMEDİM!
t KILL ALDIM, SEVİNEMEDEN GÖMDÜLER!
p {c} YERE DÜŞTÜ AMA BİRİNİ BİÇTİ!
t TAM KESTİM, BU SEFER BEN SİLİNDİM!
p BENİ ÖLDÜRDÜNÜZ, ADAMINIZ DA GİTTİ!
c {c} COŞTU, İKİ SANİYE SÜRDÜ!
t {c} İLE ADAMI ALDIM, BEDELİ AĞIR OLDU!
""")

_block("steal_win", 240, "steal win", "steal", """
p TEK YETENEKLE BARONU ÇALIP MAÇI ÇEVİRDİK! | +baron_steal +comeback =
p BARONU DA ÇALDIK, MAÇI DA! | +baron_steal
p {c} İLE BARONU ÇALIP MAÇI BİTİRDİK! | +baron_steal
p EJDERİ ÇALDIK, RAKİP MAÇTAN KOPTU! | +dragon_steal
p {c} İLE EJDERİ SÖKTÜK, MAÇI DA ALDIK! | +dragon_steal
p ÇALDIK, EZDİK, KAZANDIK!
p {c} İLE ÖNCE ÇALDIK, SONRA GÖMDÜK!
""")

_block("fb_loss", 170, "first_blood loss", "sad", """
t İLK KANI ALDIM, TAKIM MAÇI VERDİ!
t {c} İLE İLK KAN, SONRA REZALET!
t BÖYLE BAŞLAYAN MAÇ NASIL KAYBEDİLİR?!
t {c} İLE AÇILIŞ ŞAHANE, SONUÇ ÇÖP!
t İLK KANDAN SONRA KİMSE OYNAMADI!
t {c} BAŞLADI, TAKIM BATIRDI, KAYBETTİK!
""")

_block("fb_win", 165, "first_blood win", "win", """
p İLK KANDAN SONRA NEFES ALDIRMADIK!
p {c} İLK KANDAN NEXUS'A KADAR EZDİ!
p DAHA BAŞTAN SİLDİK, MAÇ BİZİM!
p {c} BAŞTAN SONA ACIMADI, KAZANDIK!
p İLK KANLA TİLTLEDİLER, SONRA DAĞILDILAR!
p {c} İLK KANLA GÖMDÜ, EKİP BİTİRDİ!
""")

_block("fb_death", 160, "first_blood kills_then_death", "death", """
t İLK KANI ALDIM, HAVAM İKİ SANİYE SÜRDÜ!
t {c} İLE İLK KANI ALDIM, ANINDA GÖMDÜLER!
p İLK KAN BENDE, ÖLDÜYSEM DE DEĞDİ!
p {c} ÖLDÜ AMA İLK KANI KAPTI!
t İLK KANDAN SONRA BENİ UNUTMADILAR!
c {c} GAZA GELDİ, YERE ÇAKILDI!
""")

_block("ace_win", 235, "ace win_now", "win", """
p BEŞİNİ DE EZDİK, NEXUS'U PATLATTIK!
p {c} İLE ACE ATIP MAÇI BİTİRDİK!
p RAKİP GRİ EKRANDAYKEN NEXUS'U YIKTIK!
p {c} VE EKİP KATLİAMLA KAPATTI!
p SON KAVGADA SİLDİK, OYUN BİTTİ!
p DÖNECEK ÜSLERİ KALMADI!
p {c} İLE HEPSİNİ GÖMDÜK, MAÇ BİTTİ!
""")

_block("multi_win", 210, "good win", "win", """
p {c} İLE HEPSİNİ EZDİM, MAÇ BİZİM! | +multi
p {c} İLE RAKİBİ OYUNDAN SOĞUTTUK! | =
c KAZANDIK, KİMİN TAŞIDIĞINI TABELA SÖYLESİN! | +multi
p PENTA DA BENİM, MAÇ DA! | +penta
p {c} QUADRA ATTI, RAKİP DAĞILDI! | +quadra
p ÜÇÜNÜ SİLDİM, MAÇI DA ALDIK! | +triple
c TAKIMI SIRTLADIM, MAÇI KOPARDIM! | +multi
p {c} TAŞIDI, RAKİP KLAVYE BIRAKTI! | +multi
p {c} KATLİAM YAPTI, MAÇ DA GELDİ! | +multi
p ACE ATTIK, MAÇI DA SÖKTÜK! | +ace
t KAZANDIRAN BENİM, HÂLÂ LAF EDEN VAR! | +multi
""")

_block("death_win", 51, "death win", "win", """
c BEN GRİ EKRANDA, TAKIM MAÇI BİTİRDİ! | +win_now
p ÖLDÜM AMA MAÇI ALDIK, AĞLAYIN!
c {c} GÖMÜLDÜ, TAKIM TAŞIDI!
p {c} ÖLDÜ, RAKİP YİNE KAYBETTİ!
p BENİ ÖLDÜRMEK YETMEDİ, KAZANDIK!
c {c} İLE ÖLE ÖLE KAZANDIK!
t ÖLÜMÜM REZALET, MAÇ BİZİM!
""")

_block("death_loss", 51, "death loss", "sad", """
t ÖLDÜM, KAYBETTİK, BU NE BİÇİM MAÇ?!
t {c} GİTTİ, MAÇ DA GİTTİ!
t BEN ÖLDÜM, TAKIM SERDİ, KAYBETTİK!
t {c} İLE BURADA BİTTİK, MAÇI VERDİK!
t HEM GÖMÜLDÜM HEM KAYBETTİK!
p {c} DÖNECEK, RÖVANŞTA SİLECEĞİM!
""")

_block("ally_dragon", 175, "ally_multi dragon", "dragon", """
p {a} TAKIMI EZDİ, EJDERİ BİZ ALDIK!
p {c} VE {a} EJDERE ÇÖKTÜ! | +dragon_mine
p {a} KATLİAM YAPTI, EJDER BELEŞ GELDİ!
c {c} İLE EJDERİ ALDIK, SAĞ OLSUN {a}!
p {a} YOLU AÇTI, EJDERİ SÖKTÜK!
c {c} TAŞINDI, {a} BİÇTİ, EJDER BİZDE! | -kill
""")

_block("laugh_death", 145, "laugh death", "comic", """
c ÖLDÜM, GÜLMEKTEN SİNİRLENEMEDİM BİLE!
c {c} ÖLDÜ, BİZ KOPTUK!
c BU ÖLÜME GÜLMEYEN BİZDEN DEĞİL!
c {c} İLE REZİL OLDUM, SES KANALI YIKILDI!
t GÜLMEYİN, ÖLDÜM BURADA!
c GÜLERKEN GÖMÜLDÜM, HARİTAYI GÖRMEDİM!
c {c} YERDE, KAHKAHALAR HAVADA!
""")

_block("argue_death", 140, "argue death", "rage", """
t {c} İLE ÖLDÜM, ASIL KAVGA SONRA BAŞLADI!
t ÖLDÜM, ŞİMDİ HERKES BENİ DİNLESİN!
t ÖLÜMÜMÜN SORUMLUSU BU TAKIM!
t {c} GÖMÜLDÜ, SUÇLU BİZİM TAKIMDA!
c GRİ EKRANDAN TAKIMA BAĞIRIYORUM!
t {c} YALNIZ ÖLDÜ, BİR DE KONUŞUYORSUNUZ!
c ÖLDÜM, EKİP BİRBİRİNE GİRDİ!
""")

_block("baron_win", 178, "baron win", "win", """
p BARONU ALDIK, NEXUS'A KADAR EZDİK!
p {c} İLE BARONU ALDIK, RAKİP ÇÖKTÜ!
p BARONDAN SONRA BİZİ DURDURAMADILAR!
p {c} MOR GÜÇLE GELDİ, NEXUS YIKILDI!
p BARON GELDİ, MAÇI SÖKÜP ALDIK!
p {c} VE BARON, RAKİP İÇİN KÂBUS!
""")

_block("shutdown_win", 172, "shutdown win", "gold", """
p SERİSİNİ DE BİTİRDİK, MAÇINI DA!
p {c} ŞİŞMİŞİ İNDİRDİ, MAÇ BİZE GELDİ!
p EN GÜVENDİKLERİ ADAMI GÖMDÜK, KAZANDIK!
p {c} İLE ADAMI PATLATTIM, RAKİP ÇÖZÜLDÜ!
p ŞİŞMİŞ ADAM BİLE ONLARI KURTARAMADI!
p {c} SERİYİ KESTİ, MAÇ BİZİM OLDU!
""")

# ===================================================================== Shorts: shooters

_block("clutch", 92, "clutch shooter", "power", """
p TAKIM YERDE, KALANLARI BEN BİÇERİM! | -death
p {c} İLE TEK BAŞIMA LOBİYİ SİLDİM!
p {v} KALDIM, HEPSİNE MEZAR OLDUM! | -death
p {c} TEK KALDI, RAKİP KAÇACAK YER ARADI!
t TAKIM ÖLDÜ, YİNE İŞ BANA KALDI!
p CLUTCH ATTIM, LOBİ SUSTU!
p {c} İLE SON ADAM BENİM, GELİN! | -death
t YATIN SİZ, BEN HALLEDERİM!
p HEPİNİZE TEK BAŞIMA YETERİM! | -death
p {c} YALNIZ DA ÖLDÜRÜR!
p CLUTCH DEDİĞİN BÖYLE ALINIR!
c TAKIM YERDEN BAĞIRIYOR, BEN KESİYORUM!
p {c} İLE CLUTCH, ADAMLAR ÇILDIRDI!
p TEK KİŞİ KALDIM, YİNE ONLAR KORKTU!
p {c} VARKEN TAKIM DÜŞSE DE BİTMEZ!
""")

_block("fps_multi", 86, "fps_multi shooter", "aim", """
p {n} KİŞİYİ TARADIM, LOBİ BOŞALDI!
p TEK ŞARJÖRLE BÖLGEYİ TEMİZLEDİM! | =
p TARADIM, DOLDURDUM, TEKRAR TARADIM!
p {c} İLE LOBİYİ HARİTADAN SİLDİM!
p {c} GELDİ, {n} KİŞİ GÖMÜLDÜ!
p SİPERDEN ÇIKAN ÖLDÜ, ÇIKMAYAN DA!
p {c} İLE {n} KILL, KATLİAM BU!
p KARŞIMA ÇIKANI BİÇTİM!
p {c} MERMİ SAYMIYOR, ADAM SAYIYOR!
c {n} KİŞİ KESTİM, TAKIM HÂLÂ KORKUYOR!
p LOBİDE NEFES ALAN KALMADI!
p {c} İLE {n} KİŞİNİN FİŞİNİ ÇEKTİM!
c KAÇ KİŞİ ÖLDÜRDÜM, BEN DE SAYAMADIM!
p SIRAYLA GELİN, HEPİNİZE MERMİ VAR! | -death
p {c} TARADI, BÖLGE SESSİZ!
""")

_block("headshot", 68, "headshot shooter", "aim", """
p KAFAYI ÇIKARAN KAFADAN YER!
p {c} İLE KAFADAN TEK ATTIM!
p KASK TAKSAN NE OLUR?! KAFADAN GİTTİN!
p KAFASINI GÖRDÜĞÜMÜ İNDİRİRİM!
p {c} NİŞAN ALDI, ADAM YIĞILDI!
p TAM KAFADAN, KONUŞMAYA GEREK YOK!
p {c} KAFADAN SİLİYOR!
p ALNININ ORTASINA BIRAKTIM!
t HİLE DİYEN GELSİN İZLESİN!
p {c} İLE BİR MERMİ, BİR KAFA!
p KAFA GÖSTERME, AFFETMEM!
p TEK MERMİ YETTİ, ADAM YOK!
p {c} KARŞISINDA KAFA ÇIKARILMAZ!
c RAKİP HİLE DİYE AĞLIYOR!
p {c} NEREDEN VURDU, ADAM GÖREMEDİ!
""")

_block("defense", 67, "defense shooter", "guard", """
p BURADAN GEÇMEK İSTEYEN GÖMÜLÜR!
p BURAYA GİRİŞ YASAK! TEK BAŞIMA SAVUNDUM! | =
p {c} BURADAYSA GEÇEMEZSİNİZ!
p ÜSTÜME GELEN GERİ DÖNEMİYOR!
p {c} İLE DUVAR GİBİYİM, DENEYİN! | -death
t TAKIM NEREDE?! HATTI BEN TUTUYORUM!
p {c} MEVZİYİ BIRAKMAZ, GELENİ KESER!
p BİR ADIM ATARSANIZ HEPİNİZİ TARARIM! | -death
p BURASI BENİM, GİREN ÖLÜR!
p {c} İLE KİMSEYİ İÇERİ SOKMADIM!
c HER YERDEN GELİYORLAR, HÂLÂ TUTUYORUZ!
p BU NOKTA DÜŞMEZ!
p {c} VARKEN BU HAT YIKILMAZ!
p SALDIRAN PİŞMAN OLDU!
p {c} İLE DALGA DALGA GELENİ ERİTTİM! | +kill
""")

_block("extract", 65, "extract shooter", "run", """
p ÇIKIŞI ALDIM, KİMSE DURDURAMADI! | -death
p {c} İLE GANİMETİ SÖKÜP ÇIKTIM!
p LOBİYİ SOYDUM, ÇIKTIM GİTTİM!
p {c} GİRDİ, ALDI, ÇIKTI! | -death
p ÇIKIŞTA PUSU KURANA SELAM OLSUN! | -death
t TAKIMI BEKLESEM ÇIKAMAZDIM! | -death
p {c} İLE TAHLİYE TAMAM, LOBİ AĞLASIN! | -death
c HERKES BENİ ARIYOR, BEN ÇIKTIM BİLE!
p ÖLDÜREMEDİNİZ, ÇANTAYLA ÇIKTIM!
p {c} SAĞ ÇIKTI, GANİMET BENDE! | -death
p GANİMET BENİM, PEŞİME DÜŞMEYİN! | -death
p {c} İLE ÇIKIŞA KADAR KİMSE DAYANAMADI! | -death
p TAHLİYE BENİM, LOBİ SİZE KALSIN! | -death
t KALBİM AĞZIMDA ÇIKTIM, BU NE LOBİ?!
p {c} VARSA BAŞKASINA GANİMET YOK! | -death
""")

_block("extract_fail", 64, "extract_fail shooter", "sad", """
t HER ŞEYİM GİTTİ, KLAVYEYİ KIRACAĞIM!
t {c} İLE ÇIKIŞA İKİ ADIM KALA YANDIM!
t O KADAR TOPLADIM, HEPSİ ÇÖP OLDU!
t {c} GİTTİ, ÇANTA GİTTİ, BİTTİM!
p GANİMETİ GERİ ALACAĞIM, BEKLEYİN!
c TAHLİYEYİ KİM KAÇIRDI?! BEN DEĞİLİM!
t {c} YANIYOR, TAHLİYE NEREDE?!
""")

_block("revive", 56, "revive shooter", "power", """
p DÜŞENİ KALDIRDIM, SAVAŞ DEVAM! | -death
c ÖLÜP DURMAYIN, KALDIRMAKTAN YORULDUM!
p {c} VARKEN KİMSE YERDE KALMAZ!
p {c} MERMİ ALTINDA ADAM KALDIRDI!
t BİR DAHA KALDIRMAM, DİKKAT EDİN!
""")

# ===================================================================== what the voice channel says about a play

_block("praise", 37, "cue_praise", "power", """
c BU EKİP ÖVDÜYSE KIYAMET KOPACAK!
p {c} İLE HERKESİ KONUŞTURDUM!
p ÖVGÜYÜ ALDIK, RAKİP AĞLASIN!
c {c} ÖVGÜ ALDI, EKİP KAFAYI YEMİŞ!
p BÖYLE OYNAYANA LAF YOK!
p EKİP BİLE ÖVDÜ, GERİSİNİ DÜŞÜNÜN!
""")

_block("nice_try", 50, "cue_nice_try", "comic", """
p İYİ DENEDİN, HÂLÂ KÖTÜSÜN!
p BU HAMLE BİZE SÖKMEZ!
p {c} KARŞISINDA BU NUMARA YEMEZ!
p DENEDİ, ELİ BOŞ KALDI!
p {c} BU OYUNA GELMEZ!
""")

_block("carry", 50, "cue_carry", "power", """
c HERKES OYNUYOR, YÜK TEK KİŞİNİN SIRTINDA!
c BU TAKIMI TAŞIYANIN BELİ KIRILDI!
t BU TAKIMI TAŞIMAK İŞKENCE!
c {c} MAÇINDA BİRİ TAŞIYOR, KALANI UYUYOR!
p {c} VARSA TAKIM TAŞINIR!
c YATANLAR SUSSUN, TAŞIYAN KONUŞSUN!
""")
