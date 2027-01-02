"""The long video's own part of the "My style" bank (after 1.2.138): one title for the whole match.

Same language and the same rules as stylebank.py (the owner's: dominance, rage or chaos; short punches, no pun from
outside the game, no narrator). What is different here:

  the match    a title names the biggest event AND how the match ended (or the twist): "PENTA VAR, GALİBİYET YOK"
  the hook     its first part is over within 50 characters (bankpick.HOOK_MAX), with a long champion name too
  ~team        the line puts it on your own team (or says nobody helped): at most one of the four titles, and never the first
               title of two videos in a row
  {q}          a line really said in the match, clearly heard and without a swear word; the rest of the line is the match

The lines live in their own list with their own version: a new long line never changes a Short's saved title
(bank.version() is part of the Shorts' keys, bank.long_version() of the long video's).
"""

from __future__ import annotations

BLOCKS: list[dict] = []

# lines of the first files that say more than is proven ("kavgası da sohbeti de bol"): never picked again. They stay in
# their file, because its text is part of the Shorts' keys.
RETIRED = (
    "{c} ile girdiğim, kavgası da sohbeti de bol bir maçla karşınızdayım!",
    "Beklemeleri attım, kavgaları ve sohbeti bıraktım: bir maçın en dolu hali burada!",
    "ACE ATTIK, KAZANDIK, ŞİMDİ SES KANALINDA KİM TAŞIDI KAVGASI!",
    "KAZANDIK, SES KANALINDA HERKES BEN TAŞIDIM DİYE BAĞIRIYOR!",
    "DÖRT KİŞİYİ BEN KESTİM, SES KANALINDA YİNE HERKES KONUŞUYOR!",
    "TAKIM DAĞILDI, KAVGA ÇIKTI, MAÇI YİNE GERİDEN GELİP ALDIK!",
    "KAYBETTİK, KİMSE SUÇU KABUL ETMİYOR, SUÇLU HEP BAŞKASI!",
    "{c} İLE NEREDEN VURDUKLARINI GÖRMEDEN ÖLDÜM, BU NASIL OYUN?!",
)
# blames your own team, in the first files (here such a line has the flag "~team"): at most one of the four titles of a video,
# and never the first one twice in a row (bankpick.long_titles)
BLAMES = (
    "PENTA ATTIĞIM MAÇI KAYBETTİK, BU TAKIMA DAHA NE YAPAYIM?!",
    "BEŞ KİŞİYİ TEK BAŞIMA SİLDİM, TAKIM SONUNDA MAÇI ÇÖPE ATTI!",
    "{c} İLE 1v9 OYNADIM, PENTA BİLE BU MAÇI KURTARMADI!",
    "{c} BEŞİNİ DE KESTİ, TAKIM MAÇI ELİYLE HEDİYE ETTİ!",
    "PENTA VAR, GALİBİYET YOK: BU TAKIMLA OYNAMAK İŞKENCE!",
    "PENTAYI BEN ATTIM, MAÇI BEN TAŞIDIM, TAKIM SADECE İZLEDİ!",
    "{c} İLE BU TAKIMI PENTAYLA TAŞIDIM, BELİM KIRILDI AMA KAZANDIK!",
    "PENTAYA KADAR TEK BAŞIMA KESTİM, TAKIM NEREDEYDİ BE?!",
    "{c} PENTA ATARKEN BİZİM EKİP UZAKTAN BAKTI, HELAL OLSUN!",
    "QUADRA ATTIM, PENTAMI KİM YEDİYSE ÇIKSIN ORTAYA, KONUŞALIM!",
    "ÜÇ KİŞİYİ BEN KESTİM, BU TAKIM HÂLÂ BENDEN KILL BEKLİYOR!",
    "{c} ÜÇ KİŞİYLE BOĞUŞURKEN BİZİMKİLER HÂLÂ FARM KASIYORDU!",
    "{k} KILL ALDIM, BU TAKIMI TAŞIYA TAŞIYA ZOR KAZANDIK!",
    "{k} KILL BENDE, MAÇ BİZDE, HÂLÂ BEN TAŞIDIM DİYENLER VAR!",
    "{c} İLE {k} KILL: 1v9 DEDİKLERİ ŞEY TAM OLARAK BU, KAZANDIK!",
    "{k} KİŞİYİ GÖMDÜM, TAKIM MAÇI YİNE ELİYLE VERDİ, KAYBETTİK!",
    "BİR MAÇTA {k} KILL ALIP KAYBETMEK NEDİR YA, BU NASIL TAKIM?!",
    "{k} KILL YETMEDİ, BU TAKIMI TAŞIYACAK ADAM DOĞMADI, KAYBETTİK!",
    "{c} İLE {k} KILL, SONUÇ YİNE BOZGUN: BU TAKIM TAŞINMIYOR!",
    "{d} KERE GRİ EKRANA BAKTIM, MAÇI VERDİK, TAKIM NEREDEYDİ?!",
    "{c} YİNE {e} KARŞISINDA, {en} ÖLÜM OLDU, TAKIM NEREDE?!",
    "BEŞİ DE ÖLMÜŞTÜ, KAYBEDEN YİNE BİZ OLDUK, BU NASIL TAKIM?!",
    "ACE ATAN TAKIM KAYBEDER Mİ?! BİZ KAYBETTİK, HELAL OLSUN!",
    "İLK KAN BİZDEYDİ, SONRA TAKIM DAĞILDI, MAÇI KAYBETTİK!",
    "{c} İLE MAÇI İLK KANLA AÇTIM, TAKIM REZİL KAPATTI, KAYBETTİK!",
    "{c} İLK KANLA EZDİ, SONRA KİMSE OYUNA DÖNMEDİ, KAYBETTİK!",
    "BU TAKIMA KATLANDIM YA, GALİBİYETİ SONUNA KADAR HAK ETTİM!",
    "{c} İLE OYNADIM, RAKİP DEĞİL BU TAKIM BİTİRDİ BENİ, KAYBETTİK!",
    "KAYBETTİK, SES KANALINDA HERKES SUÇLU, KİMSE KABUL ETMİYOR!",
    "BU TAKIMLA KAZANDIYSAK HERKESLE KAZANIRIZ, SİNİRİM BİTTİ!",
    "{c} İLE BU TAKIMI ZOR TAŞIDIK AMA MAÇ YİNE BİZİM!",
    "BU TAKIMLA KAZANMAK İMKÂNSIZ, MAÇI YİNE ÇÖPE ATTIK!",
    "KAZANILACAK MAÇ BÖYLE VERİLİR, HERKESE HELAL OLSUN, KAYBETTİK!",
    "{c} İLK KANI ALDI, GERİSİNİ DE BEN YAPACAKSAM SÖYLEYİN!",
    "{c} SERİYİ BİTİRDİ, ALTINI KAPTI, ADAMI BESLEYEN UTANSIN!",
    "{c} İLE RAKİPLE DEĞİL, BİZİM TAKIMLA BOĞUŞTUM!",
    "ÖLDÜM, KALKTIM, YİNE ÖLDÜM, TAKIM BENİ BİR KERE KURTARSIN!",
    "HERKES AYRI DERTTE, BİR MAÇ BÖYLE OYNANMAZ ARTIK!",
    "BU TAKIMLA OYNAMAK AYRI BİR SAVAŞ, GELİN SİZ GÖRÜN!",
)
# true only for the shortened video, not when the whole recording goes up as it is (the fact "raw")
CUT_ONLY = ("Boş anları attım, geriye maçın dolu dolu hali kaldı.",)


def _block(key: str, rank: int, needs: str, mood: str, lines: str, kind: str = "title") -> None:
    BLOCKS.append({"key": key, "rank": rank, "needs": needs.split(), "mood": mood, "fmt": "long", "kind": kind,
                   "lines": [ln.strip() for ln in lines.strip().splitlines() if ln.strip()]})


# ===================================================================== the big ones: more lines for the same situations

_block("penta_loss", 260, "penta loss", "sad", """
p {c} BEŞ KİŞİYİ DEVİRDİ, TAKIM YİNE DE KAYBETMENİN YOLUNU BULDU! | ~team
t BEŞTE BEŞ YAPTIM, PATLAYAN NEXUS YİNE BİZİMKİ, BU NE BİÇİM OYUN?!
t {c} İLE PENTA ATTIM, YETMEDİ, DAHA KAÇ KİŞİ ALMAM LAZIM?!
p PENTA BENİM, MAÇ ONLARIN: BU HESAP RÖVANŞTA KAPANACAK!
c PENTAYI ATAN DA BENİM, KAYBEDEN DE, TEBRİKLER TAKIM! | ~team
t {c} PENTA GETİRDİ, TAKIM BOZGUN GETİRDİ, BEN NE DİYEYİM?! | ~team
p {c} TEK KAVGADA BEŞİNİ ALDI, KAYBETSEK DE O KAVGA BENİM!
""")

_block("penta_win", 262, "penta win", "penta", """
p {c} PENTAYI ATTI, RAKİP BİR DAHA BELİNİ DOĞRULTAMADI, KAZANDIK!
p BEŞTE BEŞ YAPTIM, ÜSTÜNE MAÇI DA ALDIK, İTİRAZI OLAN YAZSIN!
t {c} İLE PENTA, ÜSTÜNE GALİBİYET: HADİ ŞİMDİ KONUŞUN BAKALIM!
c {c} BEŞİNİ DE ALDI, KAZANDIK, KİMİN TAŞIDIĞI BELLİ OLDU!
p TEK KAVGADA BEŞ KİŞİ ALDIM, BU MAÇI KİMSE ELİMDEN ALAMAZDI!
t {c} İLE PENTA ATTIM, BU MAÇI VERSEYDİK KLAVYEYİ KIRARDIM!
p {c} PENTAYLA COŞTU, KARŞI TAKIMIN MAÇI BİTTİ, KAZANDIK!
""")

_block("penta", 200, "penta", "penta", """
p {c} İLE PENTA ATTIM, BEŞİNCİ KAÇARKEN BİLE KURTULAMADI!
p BEŞ KİŞİ ÜSTÜME YÜRÜDÜ, BEŞİ DE YERDE KALDI, PENTA BENDE!
t {c} PENTA ATTI, HÂLÂ ŞANS DİYEN VARSA KARŞIMA ÇIKSIN!
c PENTA ATTIM, BU TAKIMDAN HÂLÂ BİR AFERİN ÇIKMADI, YAZIK! | ~team
p {c} İLE SAYMAYA BAŞLADIM, BEŞTE DURDUM, KARŞIDA ADAM YOK!
t {c} PENTAYI ATTI, KARŞIDA AYAKTA KALAN OLMADI! | =
""")

_block("quadra", 190, "quadra", "power", """
c {c} İLE DÖRT KİŞİLİK İŞ GÖRDÜM, GERİSİNE TAKIM BAKSIN ARTIK!
p {c} DÖRT KİŞİYE GİRDİ, DÖRDÜ DE PİŞMAN, BİRİ ZOR KAÇTI!
t DÖRDÜNÜ ALDIM, BEŞİNCİ ELİMDEN KAÇTI, UYKUM KAÇACAK!
p {c} İLE QUADRA, BU KARŞILAŞMAYI KARŞI TAKIM UNUTAMAZ!
c DÖRDÜNÜ BEN ALDIM, TAKIMIN TEK DERDİ HÂLÂ KENDİ KILL'İ! | ~team
p {c} İLE QUADRA ATTIM, BİR KİŞİ DAHA OLSA PENTA BENİMDİ!
t {c} DÖRT KİŞİ ALDI, HÂLÂ NEREDESİN DİYE SORAN VAR!
""")

_block("triple", 150, "triple", "power", """
p {c} İLE TEK KAVGADA ÜÇ KİŞİ ALDIM, KORKAN KAÇSIN!
t {c} ÜÇÜNÜ BİRDEN ALDI, GERİ KALANINI DA BEN Mİ YAPAYIM?! | ~team
c ÜÇ KİŞİYE BEN GİRDİM, TAKIM DAHA YOLDA, BU NASIL EKİP?! | ~team
p {c} İLE TRIPLE GELDİ, KARŞI TAKIM KAVGA ETMEYE KORKTU!
t TRIPLE BENDE, LAF SİZDE: BU TAKIM NASIL BU KADAR RAHAT?! | ~team
p ÜÇ KİŞİ BENİ ARADI, ÜÇÜ DE BULDU, ÜÇÜ DE PİŞMAN OLDU!
""")

_block("carry_win", 235, "kills_many win", "win", """
p {c} {k} KILL YAPTI, KARŞI TAKIM KAÇACAK YER ARADI, KAZANDIK!
t {k} KILL ALDIM, KAZANDIK, LAF EDECEK OLAN TABELAYA BAKSIN!
c {k} KILL ALDIM, KAZANDIK, EKİP ŞİMDİ PAY İSTİYOR! | ~team
p {c} İLE {k} KİŞİ ALDIM, BU MAÇIN SAHİBİ BELLİ, KAZANDIK!
t {c} İLE {k} KILL, TAKIM SIRTIMDA, GALİBİYETİ ZORLA ALDIM! | ~team
p {k} KERE KARŞIMA ÇIKTILAR, {k} KERE YATTILAR, MAÇ BİZİM!
""")

_block("carry_loss", 236, "kills_many loss", "sad", """
t {c} {k} KİŞİ ALDI, TAKIM YİNE KAYBETTİRDİ, BU NASIL ADALET?! | ~team
t {k} KILL ALDIM, KAYBETTİK, BU TAKIMA {k} KİŞİ DE AZMIŞ! | ~team
p {c} İLE {k} KILL ALDIM, KAYBETTİK AMA KARŞIDA HERKES BENİ TANIDI!
c BEN {k} KILL TOPLADIM, TAKIM GRİ EKRAN TOPLADI, KAYBETTİK! | ~team
t {c} İLE {k} KILL, NEXUS YİNE BİZDE PATLADI, YETER ARTIK!
p {k} KİŞİYİ DEVİREN BENİM, MAÇI VEREN BEN DEĞİLİM, KAYBETTİK! | ~team
""")

_block("feed_win", 230, "deaths_many win", "win", """
c {c} İLE {d} KERE ÖLDÜM, KAZANDIK, KİMSE TABELAYA BAKMASIN!
t {d} KERE ÖLDÜM, YİNE KAZANDIK, BANA LAF EDEN KENDİNE BAKSIN! | ~team
p {c} {d} KERE DÜŞTÜ, {d} KERE KALKTI, MAÇI DA SÖKTÜ ALDI!
c {d} ÖLÜM BENDE, GALİBİYET BİZDE, KİMSE BANA LAF ETMESİN!
p {c} İLE {d} KERE YATTIM, SON GÜLEN YİNE BİZ OLDUK, KAZANDIK!
t {c} {d} KERE ÖLDÜ, BİR DE KAZANDIK, RAKİP NE YAPTI BU MAÇTA?!
""")

_block("feed_loss", 228, "deaths_many loss", "sad", """
t {c} {d} KERE ÖLDÜ, MAÇ GİTTİ, BU OYUN BENİMLE UĞRAŞIYOR!
t {d} KERE ÖLDÜM, KAYBETTİK, BİR KERE DE BİRİ YARDIMA GELSİN! | ~team
c {c} İLE {d} ÖLÜM, MAÇ DA GİTTİ, SUÇLU ARAYAN BANA GELMESİN! | ~team
p {c} {d} KERE DÜŞTÜ, KAYBETTİ, YİNE DE GERİ ADIM ATMADI!
c {d} KERE ÖLDÜM, KAYBETTİK, TAKIM DA BENDEN GERİ KALMADI! | ~team
t {d} ÖLÜM, BİR YENİLGİ: BU MAÇI SİLİN HAFIZAMDAN!
p {c} {d} KERE SALDIRDI, {d} KERE DÜŞTÜ, MAÇI DA VERDİK!
""")

_block("comeback", 250, "comeback win", "win", """
p {c} İLE FARK YEDİK, PES ETMEDİK, MAÇI ÇEVİRİP ALDIK! | -enemy_ff =
p MAÇ ELDEN GİDİYORDU, GERİ ALDIK, ŞİMDİ ONLAR SUSSUN!
t {c} BU MAÇI BIRAKMADI, GERİDEN GELDİK, FF DİYEN UTANSIN! | +cue_ff ~team
c HERKES UMUDU KESMİŞTİ, GERİDEN GELDİK, ŞİMDİ HERKES KAHRAMAN! | ~team
p {c} İLE GERİDEN GELDİK, RAKİP NE OLDUĞUNU ANLAMADAN KAYBETTİ!
t BİZİ GÖMDÜK SANDINIZ, GERİDEN GELİP KAZANDIK, GEÇMİŞ OLSUN!
p {c} ÖNCE EZİLDİ, SONRA EZDİ, GERİDEN GELEN GALİBİYET BU!
""")

_block("steal_win", 255, "steal win", "steal", """
p {c} İLE SON VURUŞU ÇALDIK, KAZANDIK, RAKİP ORMANCI ÇILDIRDI!
c ONLAR UĞRAŞTI, BİZ ÇALDIK, BİR DE KAZANDIK, KİMSE ÜZÜLMESİN!
t SON VURUŞ BİZİM, MAÇ BİZİM, HÂLÂ ŞANS DİYEN VAR MI?!
p {c} VE EKİP ÇALDI, KAÇTI, KAZANDI, RAKİP ARKADAN BAKTI!
p BARONU ÇALDIK, NEXUS'A YÜRÜDÜK, KARŞI TAKIM İZLEDİ, KAZANDIK! | +baron_steal
p {c} İLE EJDERİ ÇALDIK, MAÇI KOPARDIK, RAKİP HÂLÂ ÇUKURDA! | +dragon_steal
t {c} İLE EMEĞİ ONLAR VERDİ, SON VURUŞ BİZDEN, MAÇ DA BİZİM!
""")

_block("ace_win", 205, "ace win", "win", """
t BEŞİ DE YERDE, MAÇ DA BİZDE, ŞİMDİ KİM DAHA İYİ SÖYLEYİN!
p {c} İLE ACE ATTIK, KARŞIDA NEFES ALAN KALMADI, KAZANDIK!
p BEŞİ DE YERDE, NEXUS BİZİ BEKLİYORDU, MAÇI KOPARDIK!
t {c} İLE ACE ATTIK, KAZANDIK, BU TAKIM İSTEYİNCE OYNUYORMUŞ! | ~team
c BİR KAVGADA BEŞİNİ DE ALDIK, KARŞIDA DİRENEN KALMADI, KAZANDIK!
p {c} KAVGAYA DALDI, RAKİP TAKIM TOPTAN DÜŞTÜ, MAÇI ALDIK!
t KARŞI TAKIM KOMPLE DÜŞTÜ, BUNU DA VERSEYDİK OYUNU SİLERDİM, KAZANDIK!
""")

_block("ace_loss", 206, "ace loss", "sad", """
t {c} İLE RAKİBİN BEŞİNİ DE YATIRDIK, MAÇI YİNE ALAMADIK, NASIL?!
c ACE ATTIK DİYE SEVİNDİK, SONRA DAĞILDIK, KAYBETTİK!
p {c} VE EKİP ACE ATTI, KAYBETTİK AMA O KAVGA BİZİMDİ!
t KARŞIDA KİMSE KALMADI, YİNE DE KAYBETTİK, BU TAKIM BENİ YORDU! | ~team
c {c} İLE ACE ATAN EKİP NEXUS'U UNUTTU, YİNE KAYBETTİK! | ~team
t RAKİBİ TOPTAN YATIRDIK, NEXUS'U YIKAN YİNE ONLAR OLDU, KAYBETTİK!
p {c} BEŞLİYİ YERE SERDİ, MAÇ KAÇTI, RÖVANŞTA HESAP SORULUR!
""")

_block("win", 110, "win", "win", """
p {c} GELDİ, KAVGAYI ÇIKARDI, MAÇI ALDI, GERİSİ LAF!
t {c} İLE KAZANDIK AMA BU TAKIM ÖMRÜMDEN ÖMÜR GÖTÜRDÜ! | ~team =
c KAVGA, BAĞIRIŞ, SUÇLAMA, SONUNDA GALİBİYET: BU EKİP BÖYLE! | +argue
p KARŞI TAKIM DİRENDİ, BİZ BASTIRDIK, MAÇI SÖKE SÖKE ALDIK! | =
p {c} İLE HIZ KESMEDİK, NEXUS'U BAŞLARINA YIKTIK, KAZANDIK!
c {c} İLE KAZANDIK, KİMİN TAŞIDIĞI KONUSUNDA KAVGA ÇIKAR!
t ZAFER EKRANINI GÖRDÜK YA, BU TAKIMLA BU DA MUCİZE! | ~team
""")

_block("loss", 112, "loss", "sad", """
t YİNE KAYBETTİK, SİNİRDEN KOLTUĞA SIĞMIYORUM, OLMAZ BÖYLE!
t {c} İLE HER ŞEYİ DENEDİM, TAKIM YİNE KAYBETTİRDİ, PES! | ~team
c BEN KAVGADAYIM, TAKIM BAŞKA YERDE, SONUÇ BELLİ: KAYBETTİK! | ~team
p {c} SON ANA KADAR VURDU, KAYBETTİK AMA KOLAY ALAMADILAR!
t BU MAÇ NASIL VERİLİR, BİRİ BANA ANLATSIN, KAYBETTİK!
c {c} İLE KAYBETTİK, BU EKİPLE KAZANANA ÖDÜL VERSİNLER! | ~team
p BUGÜN SİZ ALDINIZ, RÖVANŞTA O NEXUS BAŞINIZA YIKILACAK!
t {c} İLE KAYBETTİK, TAKIMDA SUÇU ÜSTLENEN BİR KİŞİ YOK! | ~team
""")

# ===================================================================== the smaller ones: at least five each

_block("nemesis", 215, "nemesis", "death", """
c {e} GELDİ, {en} KERE ÖLDÜM, BU ADAMIN BENİMLE DERDİ NE?!
""")
_block("steal", 185, "steal", "steal", """
t {c} İLE SON VURUŞ BİZİM, ŞANS DİYEN BİR DAHA İZLESİN!
c RAKİP HAZIRLIK YAPTI, BİZ GELİP ÇALDIK, YÜZLERİ DÜŞTÜ!
""")
_block("baron_win", 180, "baron win", "win", """
p {c} İLE BARON BİZDE, NEXUS'A DÜZ YÜRÜDÜK, MAÇI ALDIK!
t BARONU ZOR ALDIK, MAÇI DAHA ZOR, SİNİRLERİM HARAP, KAZANDIK!
""")
_block("fb_win", 170, "first_blood win", "win", """
t {c} İLK KANI ALDI, SONRA TAKIMI DA TAŞIDI, KAZANDIK! | -deaths_many -carried
c İLK KAN BENDEN, GERİSİ KAVGA GÜRÜLTÜ, MAÇI YİNE ALDIK!
""")
_block("fb_loss", 172, "first_blood loss", "sad", """
c İLK KANI ALDIM, HAVAYA GİRDİK, SONRASI REZALET, KAYBETTİK!
p {c} İLE İLK KAN BENİMDİ, KAYBETTİK, RÖVANŞI DA ALIRIM!
""")
_block("argue_loss", 179, "argue loss", "rage", """
c {c} İLE MAÇA GİRDİM, SES KANALINDA SAVAŞ ÇIKTI, KAYBETTİK!
t KİM SUÇLU DİYE BAĞIRIRKEN MAÇI VERDİK, ALIN SİZE TAKIM! | ~team
""")
_block("laugh_win", 176, "laugh win", "comic", """
c KAHKAHADAN SES KANALI ÇÖKTÜ, MAÇI YİNE DE BİZ KAZANDIK!
t {c} İLE KAZANDIK AMA BU EKİPTE CİDDİ OLAN BİR KİŞİ YOK!
""")
_block("laugh_loss", 177, "laugh loss", "comic", """
c {c} İLE MAÇ GİTTİ, EKİP HÂLÂ KAHKAHA ATIYOR, KAYBETTİK!
t MAÇ ELDEN GİDİYOR, HERKES GÜLÜYOR, AL İŞTE KAYBETTİK!
""")
_block("first_blood", 100, "first_blood", "power", """
c İLK KAN BENDEN, TAKIM HEMEN HAVAYA GİRDİ, KAVGA BİTMEDİ!
p {c} İLK KANI KAPTI, RAKİP MAÇA YERDEN BAŞLADI!
t {c} İLE İLK KAN BENDEN, BU TAKIM BUNU DA UNUTUR ŞİMDİ! | ~team
""")
_block("shutdown", 105, "shutdown", "gold", """
p {c} İLE SERİ YAPAN ADAMI YERE SERDİM, ÖDÜL CEBİMDE!
c ADAMI BİZİMKİLER ŞİŞİRDİ, {c} İNDİRDİ, ÖDÜL DE BENDE! | ~team
""")
_block("argue", 90, "argue", "rage", """
t BU MAÇTA EN ÇOK TAKIMLA UĞRAŞTIM, RAKİP DAHA SAKİNDİ! | ~team
c {c} İLE OYNUYORUM, KULAKLIKTA KAVGA VAR, HERKES HAKLI!
""")
_block("laugh", 92, "laugh", "comic", """
t {c} İLE CİDDİ OYNAYACAKTIM, BU EKİP BENİ BİTİRDİ!
c KAHKAHADAN RAKİBİ DUYMADIK, MAÇ KENDİ KENDİNE OYNANDI!
c EKİP KOPTU, MAÇ ARKA PLANDA KALDI, KAHKAHA HİÇ BİTMEDİ!
t CİDDİ BİR MAÇ İSTEDİM, BU EKİP BENİ YİNE GÜLDÜRDÜ, AL İŞTE!
c {c} ORADA SAVAŞIYOR, BİZ BURADA GÜLMEKTEN ÖLÜYORUZ!
c {c} İLE GÜLMEKTEN HARİTAYA BAKAMADIM, NE OLDU BİLMİYORUM!
c BU KAHKAHAYLA MAÇ MI OYNANIR, EKİP TAMAMEN DAĞILDI!
t HANGİ TUŞA BASTIM BİLMİYORUM, GÜLDÜRMEYİN BENİ ARTIK!
t GÜLMEKTEN KARNIM AĞRIDI, BU EKİPLE OYUN OYNANMAZ ARTIK!
p {c} CİDDİ, BİZ DEĞİLİZ, KAHKAHA ATA ATA SALDIRDIK!
""")
_block("death", 70, "death", "death", """
t {c} İLE BİR DALDIM, ÇIKAMADIM, TAKIM NEREDEYDİ BE?! | ~team
p ÖLDÜM DİYE SEVİNMEYİN, KALKTIM YİNE ÜSTÜNÜZE GELDİM! | +deaths_two
t {c} İLE YERE YIĞILDIM, BU RAKİBİN BENİMLE DERDİ NE?!
""")

# nothing is proven: what every match of a player is like, and nothing that did or didn't happen
_block("general", 20, "", "talk", """
c BU MAÇTA KİM NE YAPIYOR BELLİ DEĞİL, ALIN SİZE KAOS!
t BU TAKIMI BANA KİM VERDİ, EŞLEŞTİREN ÇIKSIN KONUŞSUN! | ~team
p KARŞIMA KİM ÇIKARSA ÇIKSIN, BU HARİTADA GERİ ADIM YOK!
c HERKES KENDİ MAÇINI OYNUYOR, BEN HANGİSİNDEYİM BİLMİYORUM! | ~team
t BÖYLE EŞLEŞTİRME OLMAZ, BU LOBİYİ KURAN KENDİSİ OYNASIN!
p RAKİP HAZIRSA BEN HAZIRIM, BU KORİDORDA ACIMAK YOK!
c PLAN YOK, DÜZEN YOK, TAKIM VAR MI ONU DA BİLMİYORUM! | ~team
t SAKİN OYNAYACAKTIM, BU LOBİ YİNE SİNİRLERİMİ BOZDU!
p BU OYUNUN KRALI GELDİ, YOLUMA ÇIKAN GRİ EKRANA BAKAR!
t TAKIM ARKADAŞI DEDİKLERİ BU MU YANİ, BENİ KİMSE TUTMASIN! | ~team
c ORMANCI NEREDE, DESTEK NEREDE, BU NASIL BİR MAÇ YA?! | ~team
p SALDIRMADAN DURAMIYORUM, KARŞIMDAKİ KENDİNİ KOLLASIN!
t HER MAÇ AYNI ÇİLE, BU OYUNU KİM İNDİRTTİ BANA?!
c BEŞ KİŞİ BEŞ AYRI OYUN OYNUYOR, KAZANAN KİM BELLİ DEĞİL! | ~team
t TEK İSTEDİĞİM DÜZGÜN BİR TAKIMDI, GELENE BAKIN HELE! | ~team
c HARİTA BİR TARAFTA, BİZİM AKLIMIZ BAŞKA TARAFTA, OLMUYOR!
p KİMSE BENİM KORİDORUMDA RAHAT EDEMEZ, GELEN PİŞMAN OLUR!
t BU LOBİYE GİRDİĞİME BİN PİŞMANIM, TAKIMI GÖREN ANLAR! | ~team
t BEN NEYLE UĞRAŞIYORUM YA, İZLEYİN DE SİZ KARAR VERİN!
c {c} BİR YANDA, EKİP BAMBAŞKA BİR YANDA, TAM BİR KARGAŞA! | ~team
p {c} BENDE, KORKAN KORİDORA HİÇ ÇIKMASIN, GELİYORUM!
t {c} İLE BU TAKIMA SABIR DAYANMAZ, YETTİ ARTIK BE! | ~team
c {c} SEÇTİM, GERİSİ KAVGA KIYAMET, BU OYUNDA DUR DURAK YOK!
p {c} GELDİ, KARŞI TAKIM SAKLANACAK YER ARASIN!
t {c} İLE ÇILDIRMADAN BİR MAÇ OYNAYAMADIM, KİMİN ESERİ BU?!
""")

# ===================================================================== situations the long video didn't have

_block("quadra_win", 222, "quadra win", "power", """
p {c} İLE QUADRA ATTIM, KALAN BİR KİŞİ MAÇI KURTARAMADI, KAZANDIK!
t DÖRT KİŞİ ALDIM, PENTA KAÇTI, GALİBİYETİ KAÇIRMADIM!
p {c} DÖRT KİŞİ KESTİ, KARŞI TAKIMIN SESİ KESİLDİ, KAZANDIK!
c QUADRA DA BENDE, GALİBİYET DE, RAKİP NE YAPSIN!
p {c} QUADRAYI KOYDU, EKİP MAÇI BİTİRDİ, İŞ BU KADAR!
""")
_block("quadra_loss", 224, "quadra loss", "sad", """
t {c} İLE DÖRDÜNÜ ALDIM, ÖNCE PENTA KAÇTI, SONRA MAÇ KAÇTI!
t DÖRT KİŞİ ALDIM YA DÖRT, BU MAÇ YİNE NASIL KAYBEDİLDİ?!
c {c} DÖRDÜNÜ ALDI, TAKIM BİRİNE YETİŞEMEDİ, KAYBETTİK! | ~team
p QUADRA ATAN ADAMI ÜZDÜNÜZ, KAYBETTİK, RÖVANŞTA ACIMAM!
c {c} İLE QUADRA BENDEN, YENİLGİ TAKIMDAN, KAYBETTİK! | ~team
""")
_block("triple_win", 208, "triple win", "win", """
p {c} İLE ÜÇ KİŞİYİ TEK KAVGADA ALDIM, MAÇI DA ALDIK!
p TRIPLE ATTIM, RAKİP TUTUNAMADI, GALİBİYET BİZDE!
t {c} ÜÇ KİŞİ ALDI, KAZANDIK, TAKIM BUNU DA BEĞENMEZ! | ~team
c ÜÇÜNÜ BEN ALDIM, KAZANINCA HERKES KENDİNİ ÖVDÜ! | ~team
p {c} TRIPLE ÇIKARDI, KARŞI TAKIM ÇÖZÜLDÜ, MAÇI KAPTIK!
""")
_block("triple_loss", 209, "triple loss", "sad", """
t {c} İLE TRIPLE ATTIM, TAKIM YİNE ÇÖKTÜ, MAÇI KAYBETTİK! | ~team
t ÜÇ KİŞİ ALIYORUM, DÖNÜYORUM, YİNE KAYBETMİŞİZ, BU NE?!
c {c} TRIPLE ATTI, EKİP BAKTI, SONUNDA NEXUS GİTTİ, KAYBETTİK! | ~team
p ÜÇ KİŞİYİ YATIRAN BENİM, KAYBETTİK DİYE SUSACAK DEĞİLİM!
c {c} ÜÇÜNÜ YATIRDI, KALAN İKİSİ BİZE YETTİ, KAYBETTİK!
""")
_block("double_win", 128, "double win", "win", """
p {c} İLE İKİ KİŞİYİ BİR KAVGADA ALDIM, MAÇ DA BİZDE KALDI!
p İKİSİNİ PEŞ PEŞE YATIRDIM, RAKİP DAĞILDI, KAZANDIK!
t {c} İKİ KİŞİ ALDI, KAZANDIK, BİR TEŞEKKÜR EDEN YOK! | ~team
c İKİ KİŞİYİ BEN ALDIM, KAZANDIK, EKİP POZ VERİYOR! | ~team
p {c} İLE DOUBLE KILL, ARKASINDAN ZAFER, KARŞI TAKIM SUSTU!
""")
_block("double_loss", 130, "double loss", "sad", """
t {c} İLE İKİ KİŞİ ALDIM, TAKIM DÖRT KİŞİ VERDİ, KAYBETTİK! | ~team
t İKİSİNİ BİRDEN ALDIM, MAÇI YİNE KAYBETTİK, BEN NE YAPAYIM?!
c {c} İKİ KİŞİYLE UĞRAŞTI, TAKIM MAÇI BIRAKTI, KAYBETTİK! | ~team
p DOUBLE KILL ATTIM, KAYBETTİK, O İKİSİ BENİ UNUTMAZ!
c {c} İLE İKİSİNİ YATIRDIM, DÖNÜP BAKTIM, MAÇI VERMİŞİZ!
""")
_block("thrown", 245, "thrown loss", "sad", """
t {c} İLE FARKI AÇTIK, SONRA HEPSİNİ GERİ VERDİK, KAYBETTİK!
t ÖNDEYDİK, FARK VARDI, BU MAÇ ELDEN NASIL GİDER YA?!
c KAZANDIK DİYE GEVŞEDİK, MAÇI ELİMİZLE TESLİM ETTİK!
t {c} İLE ÖNE GEÇTİK, TAKIM GERİ VERDİ, KAYBETTİK, HELAL SİZE! | ~team
c {c} İLE ÖNDEYKEN KAYBETMEYİ BAŞARDIK, BRAVO TAKIMA! | ~team
p FARK BİZDEYDİ, MAÇ ONLARA GİTTİ, RÖVANŞTA GÖRÜŞÜRÜZ!
""")
_block("aces_win", 216, "aces_two win", "win", """
p {c} İLE {ac} KERE ACE ATTIK, RAKİP KALKMAKTAN BIKTI, KAZANDIK!
p BU MAÇTA {ac} ACE VAR, KARŞI TAKIM HER KAVGADA YERDE, KAZANDIK!
c {ac} ACE ATAN EKİP MAÇI BU KADAR ZOR MU BİTİRİR, KAZANDIK YA! | ~team
p {c} VE EKİP {ac} ACE ÇIKARDI, KAVGA ÇIKARAN PİŞMAN OLDU!
t {c} İLE {ac} ACE, BİR GALİBİYET, DAHA NE İSTİYORSUNUZ BE?!
""")
_block("aces_loss", 218, "aces_two loss", "sad", """
t {c} İLE {ac} KERE ACE ATTIK, YİNE KAYBETTİK, AKIL ALACAK İŞ DEĞİL!
t BU MAÇTA {ac} ACE BİZDEN, KAZANAN ONLAR, NASIL OLDU BU?!
c {ac} KERE HEPSİNİ YATIRDIK, NEXUS'A GİDEN YOK, KAYBETTİK! | ~team
p {c} VE EKİP {ac} KERE HEPSİNİ DEVİRDİ, KAYBETTİK AMA KORKTULAR!
c {c} İLE {ac} ACE VAR, MAÇ YOK: KAVGADA ASLAN, HARİTADA KAYIP!
""")
_block("dragons_win", 166, "dragons_two win", "dragon", """
p {c} İLE {dr} EJDER TOPLADIK, KARŞI TAKIM BAKAKALDI, KAZANDIK!
p EJDER ÇUKURU BİZİMDİ, {dr} TANE KAPTIK, GALİBİYET DE BİZE KALDI!
t {dr} EJDER ALDIK, KAZANDIK, ORMANCIYA LAF EDEN SUSSUN!
c {c} İLE {dr} EJDER BİZDE, RAKİP ORMANCI ORTADA YOK, KAZANDIK!
p {c} VE EKİP {dr} EJDERİ KAPTI, RAKİP ÇUKURA GİREMEZ OLDU!
""")
_block("baron_loss", 184, "baron_enemy loss", "sad", """
t {c} İLE DİRENDİK, BARONU VERDİK, MAÇ DA GİTTİ, KAYBETTİK!
t BARON ONLARA GİTTİ, NEXUS BİZDE PATLADI, KİM BAKIYORDU ORAYA?! | ~team
c BARONU VERDİK, NEXUS'U VERDİK, VERECEK BAŞKA ŞEY KALMADI!
c {c} KORİDORDA SAVAŞTI, TAKIM BARONU HEDİYE ETTİ, KAYBETTİK! | ~team
p {c} İLE KAYBETTİK, BARON ONLARIN OLSUN, RÖVANŞ BENİM!
""")
_block("steal_loss", 232, "steal loss", "sad", """
t {c} İLE ELLERİNDEN ÇALDIK, MAÇI YİNE VEREN BİZ OLDUK!
c BİZ ÇALDIK, ONLAR KAZANDI: BU TAKIM ÇALMAYI BİLİR, BİTİRMEYİ BİLMEZ! | ~team
t SON VURUŞU KAPTIK, MAÇI KAPTIRDIK, KAYBETTİK, İNANAMIYORUM!
p {c} VE EKİP ÇALDI, KAYBETTİK AMA ORMANCILARI BUNU UNUTMAZ!
c {c} İLE ÇALDIK, SEVİNDİK, KAYBETTİK, ÜÇÜ DE AYNI MAÇTA!
""")
_block("nemesis_win", 226, "nemesis win", "win", """
p {e} {en} KERE KESTİ BENİ, MAÇI YİNE BİZ ALDIK, GEÇMİŞ OLSUN!
t {c} İLE ÖLE ÖLE OYNADIM, {e} SEVİNDİ, MAÇI KAZANAN BİZİZ!
c {e} {en} KERE ÖLDÜRDÜ BENİ, KAZANAN YİNE BİZİZ, HAZMETSİN!
p {c} {en} KERE {e} YÜZÜNDEN DÜŞTÜ, SON SÖZÜ YİNE BİZ SÖYLEDİK!
c {c} İLE KAZANDIK, {e} O {en} KILL'İ BOŞUNA ALMIŞ!
""")
_block("nemesis_loss", 227, "nemesis loss", "sad", """
t {c} İLE OYNAYAMADIM, {e} {en} KERE ÖLDÜRDÜ, BİR DE KAYBETTİK!
t {e} {en} KERE ÜSTÜMDEN GEÇTİ, KAYBETTİK, TAKIM NEREDEYDİ?! | ~team
c {e} BENİ {en} KERE ALDI, MAÇI DA ALDI, EVE DE GELSİN BARİ!
p {c} İLE KAYBETTİK, {e} BU {en} KILL'İN HESABINI VERECEK!
c {c} KAÇTI, {e} KOVALADI, {en} KERE ÖLDÜM, KAYBETTİK!
""")
_block("fb_enemy_win", 168, "fb_enemy win", "win", """
p {c} İLE İLK KANI VERDİK, MAÇI VERMEDİK, KAZANAN BİZİZ!
p İLK KAN ONLARIN, SON SÖZ BİZİM: BU MAÇI SÖKE SÖKE KAZANDIK!
c İLK KAN GİTTİ, MORAL GİTTİ, SONRA BİR GAZA GELDİK, KAZANDIK!
t İLK KANI ALDIK DİYE SEVİNDİNİZ, KAZANAN YİNE {c} OLDU!
p {c} İLK KANA ALDIRMADI, MAÇIN SONUNDA GÜLEN BİZ OLDUK!
""")
_block("wiped_win", 212, "ace_enemy win", "win", """
p {c} VE EKİP ACE YEDİ, KALKTI, MAÇI YİNE ALDI, AĞLAYIN!
p BEŞİMİZ DE ÖLDÜK, KALKTIK, NEXUS'U YİNE BİZ PATLATTIK!
c BEŞİMİZ BİRDEN YATTIK, KAZANAN YİNE BİZİZ, NASIL OLDU SORMAYIN!
t {c} İLE ACE YEDİK, REZİL OLDUK, SONRA DA MAÇI KAZANDIK!
p {c} ÖLDÜ, TAKIM ÖLDÜ, BU MAÇ ÖLMEDİ, GALİBİYET BİZİM!
""")
_block("enemy_multi_loss", 214, "enemy_multi loss", "sad", """
t {x} BİZİ TOPTAN BİÇTİ, KAYBETTİK, BUNU BU HALE KİM GETİRDİ?! | ~team
t {c} İLE {x} KARŞISINDA DAYANAMADIK, MAÇI KAYBETTİK, YETER!
c {x} COŞTU, BİZİMKİLER SIRAYA GİRDİ, KAYBETTİK, ALKIŞLAYIN! | ~team
p {c} {x} İLE HESABI KAPATACAK, KAYBETTİK AMA DAHA BİTMEDİ!
c {c} DİRENDİ, {x} DURMADI, TAKIM DAĞILDI, MAÇI VERDİK! | ~team
""")
_block("enemy_multi_win", 210, "enemy_multi win", "win", """
p {x} BİZİ SIRAYLA DİZDİ, YİNE YETMEDİ, KAZANDIK!
p {c} GERİ ADIM ATMADI, {x} BOŞUNA COŞTU, MAÇI BİZ KAZANDIK!
t {x} BU KADAR NASIL ŞİŞTİ BE?! NEYSE Kİ MAÇI BİZ ALDIK!
c {x} TAKIMI DAĞITTI, KİM BESLEDİ BİLMİYORUM AMA KAZANDIK! | ~team
p {c} VE EKİP KAZANDI, {x} TEK BAŞINA COŞMUŞ, NE FAYDA!
""")
_block("ally_win", 164, "ally_multi win", "win", """
c {a} KUDURDU, BİZ ARKASINDAN KOŞTUK, MAÇI DA KAZANDIK!
p {c} VE {a} AYNI TAKIMDA, KARŞI TARAF NE YAPSIN, KAZANDIK!
t {a} COŞTU TAMAM DA BEN DE ORADAYDIM BE, KAZANDIK!
c {c} ALKIŞLIYOR, {a} HEPSİNİ TOPLUYOR, GALİBİYET BİZDE!
p {a} ÖNÜNE GELENİ YATIRDI, {c} ARKASINI TOPLADI, KAZANDIK!
""")
_block("carried", 242, "carried win", "win", """
c {c} İLE YAN GELDİM YATTIM, TAKIM KAZANDIRDI, BELEŞ GALİBİYET!
c MAÇ BOYU GEZDİM, TAKIM TAŞIDI, KAZANDIK, ELLERE SAĞLIK!
t {c} İLE KENDİMİ TAŞITTIM, KAZANDIK, UTANMIYORUM DA!
p {c} ORADA DURDU, TAKIM RAKİBİ EZDİ, GALİBİYET CEBİMDE!
c BEN DAHA ISINAMADAN TAKIM MAÇI KAZANDI, BELEŞE KONDUM!
""")

# ===================================================================== shooters: a whole session, no result is ever known

_block("fps_clutch", 160, "clutch shooter", "aim", """
p EKİP DÜŞTÜ, TEK KALDIM, HEPSİNİ TEK TEK TOPLADIM, LOBİ SUSTU!
t TAKIM YERDE YATIYOR, BÜTÜN İŞİ YİNE BEN YAPTIM, NEREDESİNİZ?! | ~team
p SON KİŞİ BENDİM, KOLAY HEDEF SANDILAR, HEPSİ PİŞMAN OLDU!
c HERKES ÖLDÜ, İŞ YİNE BANA KALDI, BU EKİP BENSİZ NE YAPACAK?! | ~team
p TEK BAŞIMA KALDIM, KAÇMADIM, BU ODADAN ÇIKAN BEN OLDUM! | -extract_fail
""")
_block("fps_multi", 155, "fps_multi shooter", "aim", """
p BİR ŞARJÖRE {n} KİŞİ SIĞDI, KARŞI EKİP HÂLÂ NEREDEN YEDİĞİNİ ARIYOR!
p {n} KİŞİ PEŞ PEŞE ÖNÜME ÇIKTI, HİÇBİRİ GERİ DÖNEMEDİ, BÖLGE BENİM!
t {n} KİŞİ ALDIM, ŞANS DİYEN AYNI BÖLGEYE BİR DAHA GELSİN!
c {n} KİŞİYİ BEN ALDIM, EKİP GELİP ÇANTALARI TOPLADI, OH NE ALA! | ~team
p ONLAR {n} KİŞİYDİ, BEN TEK, AYAKTA KALAN BELLİ!
""")
_block("fps_extract", 150, "extract shooter", "gold", """
p ÇANTAYI DOLDURDUM, SAĞ SALİM ÇIKTIM, BU GANİMET ARTIK BENİM!
t ÇIKIŞI YAPTIM, ÇANTA BENDE, PEŞİMDEN GELEN AĞLASIN!
c ÇANTAYI BEN TAŞIDIM, EKİP BÖLÜŞMEYE GELDİ, YİNE DE ÇIKTIK! | ~team
p NE VARSA TOPLADIM ÇIKTIM, BÖLGEDE SİZE BİR ŞEY KALMADI!
t O ÇANTAYI BENDEN ALAMADILAR, ÇIKTIM GİTTİM, ŞİMDİ KONUŞUN!
""")
_block("fps_extract_fail", 152, "extract_fail shooter", "sad", """
t ÇANTA DOLUYDU, ÇIKIŞ ŞURADAYDI, HER ŞEYİM GİTTİ, OLMAZ BÖYLE!
t BÜTÜN GANİMET ÜSTÜMDEYDİ, ÇIKAMADIM, BU NASIL SON YA?!
c ÇANTAYI BEN DOLDURDUM, BAŞKASI GÖTÜRDÜ, AFİYET OLSUN!
p O ÇANTAYI ALAN DUYSUN: BİR DAHAKİ GİRİŞTE PEŞİNDEYİM!
c BİR ÇANTA DOLUSU GANİMET BİR ANDA GİTTİ, EKİP BİRBİRİNE BAKTI!
""")

# ===================================================================== something that was really said, and the match around it

_block("quote_penta_win", 262, "penta win", "penta", """
p "{q}" BU MAÇTA PENTA DA VAR, GALİBİYET DE!
""", kind="quote")
_block("quote_penta_loss", 260, "penta loss", "sad", """
t "{q}" PENTA VAR, GALİBİYET YOK, KAYBETTİK!
""", kind="quote")
_block("quote_penta", 200, "penta", "penta", """
p "{q}" PENTA ATTIĞIM MAÇIN ÖZETİ TAM BU!
""", kind="quote")
_block("quote_steal_win", 255, "steal win", "steal", """
p "{q}" ÇALDIK, KAZANDIK, GERİSİ LAF!
""", kind="quote")
_block("quote_comeback", 250, "comeback win", "win", """
p "{q}" GERİDEN GELDİK, MAÇI YİNE ALDIK!
""", kind="quote")
_block("quote_thrown", 245, "thrown loss", "sad", """
t "{q}" ÖNDEYDİK, YİNE KAYBETTİK!
""", kind="quote")
_block("quote_carry_win", 235, "kills_many win", "win", """
p "{q}" {k} KILL ALDIM, MAÇI KAZANDIK!
""", kind="quote")
_block("quote_carry_loss", 236, "kills_many loss", "sad", """
t "{q}" {k} KILL ALDIM, YİNE KAYBETTİK!
""", kind="quote")
_block("quote_feed_win", 230, "deaths_many win", "win", """
c "{q}" {d} KERE ÖLDÜM, YİNE KAZANDIK!
""", kind="quote")
_block("quote_feed_loss", 228, "deaths_many loss", "sad", """
t "{q}" {d} KERE ÖLDÜM, MAÇ DA GİTTİ!
""", kind="quote")
_block("quote_multi_win", 222, "win good", "power", """
p "{q}" DÖRT KİŞİ ALDIM, MAÇI KAZANDIK! | +quadra
p "{q}" ÜÇ KİŞİ ALDIM, MAÇI KAZANDIK! | +triple
p "{q}" ACE ATTIK, MAÇI KAZANDIK! | +ace
""", kind="quote")
_block("quote_multi_loss", 224, "loss good", "sad", """
t "{q}" DÖRT KİŞİ ALDIM, YİNE KAYBETTİK! | +quadra
t "{q}" ÜÇ KİŞİ ALDIM, YİNE KAYBETTİK! | +triple
t "{q}" ACE ATTIK, YİNE KAYBETTİK! | +ace
""", kind="quote")
_block("quote_win", 110, "win", "win", """
p "{q}" {c} İLE BU MAÇI KAZANDIK!
c "{q}" NE OLDUYSA OLDU, KAZANDIK!
p "{q}" SONUÇ YİNE GALİBİYET, AĞLAYIN!
p "{q}" BÖYLE MAÇ ALINIR, KAZANDIK!
""", kind="quote")
_block("quote_loss", 112, "loss", "sad", """
t "{q}" {c} İLE BU MAÇI KAYBETTİK!
c "{q}" NE YAPTIYSAK OLMADI, KAYBETTİK!
t "{q}" SONUÇ YİNE BOZGUN, YETER ARTIK!
t "{q}" BÖYLE MAÇ MI VERİLİR, KAYBETTİK!
""", kind="quote")
_block("quote_talk", 92, "", "comic", """
c "{q}" BU MAÇTA GÜLMEKTEN OYNAYAMADIK! | +laugh
c "{q}" BU MAÇTA BİRBİRİMİZE GİRDİK! | +argue
c "{q}" {c} İLE MAÇIN ÖZETİ TAM BU!
c "{q}" BU KAYDIN ÖZETİ TAM OLARAK BU! | -champ
""", kind="quote")

# ===================================================================== the description's first sentence: as loud as the title

_block("intro", 0, "", "talk", """
{c} ile penta attım, beşini de yere serdim, sonuç yine bozgun! | +penta +loss
Penta attığım maçı kaybettik, bu takıma daha ne yapayım! | +penta +loss
{c} ile beş kişiyi haritadan sildim, üstüne maçı da söke söke aldık! | +penta +win
Penta bende, galibiyet bizde, itirazı olan izlesin! | +penta +win
Beş kişi üstüme geldi, beşi de yerde kaldı, penta benim! | +penta
{c} ile dört kişiyi peş peşe aldım, maçı da bırakmadık! | +quadra +win
{c} ile dört kişi aldım, penta da kaçtı, maç da kaçtı! | +quadra +loss
{c} ile dört kişiyi peş peşe yere serdim, penta bir kişiyle kaçtı! | +quadra
{c} ile tek kavgada üç kişi aldım, maçı da kopardık! | +triple +win
{c} ile tek kavgada üç kişi aldım, takım yine de maçı verdi! | +triple +loss
{c} ile tek kavgada üç kişiyi birden aldım, kaçan kurtuldu! | +triple
{c} ile iki kişiyi peş peşe yatırdım, maç da bizde kaldı! | +double +win
{c} ile iki kişiyi peş peşe yatırdım, yine de kaybettik! | +double +loss
Ellerinden çaldık, üstüne maçı da kazandık, rakip hâlâ konuşuyor! | +steal +win
Çaldık, sevindik, sonra maçı yine kaybettik! | +steal +loss
Herkes bu maç bitti derken geriden geldik ve söke söke aldık! | +comeback +win
{c} ile farkı açtık, ezdik, sonra hepsini elimizle geri verdik! | +thrown +loss
Öndeydik, kazanıyorduk, bu maçı nasıl verdik ben de bilmiyorum! | +thrown +loss
{c} ile {k} kişiyi yere serdim, takımı da sırtımda götürdüm, kazandık! | +kills_many +win
{c} ile {k} kişiyi yere serdim, takım yine de maçı verdi! | +kills_many +loss
{c} ile {d} kere öldüm, maçı yine biz aldık, rakip ağlasın! | +deaths_many +win
{c} ile {d} kere gri ekrana baktım, üstüne maçı da kaybettik! | +deaths_many +loss
{c} ile {ac} kere ace attık, karşı takım yerden kalkamadı, kazandık! | +aces_two +win
{c} ile {ac} kere ace attık, bu maçı yine de kaybettik! | +aces_two +loss
{c} ile rakip takımı toptan yere serdik, maçı da aldık! | +ace +win
{c} ile rakip takımı toptan yere serdik, maçı yine de veren biz olduk! | +ace +loss
Takım olarak yere serildik, kalktık, maçı yine biz aldık! | +ace_enemy +win
{e} beni tam {en} kere öldürdü, maçı yine biz kazandık! | +nemesis +win
{e} beni tam {en} kere öldürdü, üstüne maçı da kaybettik! | +nemesis +loss
{x} önüne geleni biçti, tutamadık, kaybettik! | +enemy_multi +loss
{x} önüne geleni biçti, yine de maçı alan biz olduk! | +enemy_multi +win
{a} kudurdu, {c} arkasını topladı, maçı aldık! | +ally_multi +win
{dr} ejder topladık, karşı takımı çukura sokmadık, kazandık! | +dragons_two +win
Baronu da aldık, maçı da aldık, karşı takım baka kaldı! | +baron +win
Baronu da verdik, maçı da verdik, suçlu arayan takıma baksın! | +baron_enemy +loss
{c} ile ilk kanı da aldım, maçı da aldık! | +first_blood +win
İlk kan bizde başladı, maç onlarda bitti! | +first_blood +loss
İlk kanı verdik, maçı vermedik! | +fb_enemy +win
{c} ile neredeyse hiçbir şey yapmadan bu maçı kazandım, takım sağ olsun! | +carried +win
Takımla kavga ede ede bu maçı yine kazandık! | +argue +win
Rakibi bıraktık, birbirimizi yedik, maçı da kaybettik! | +argue +loss
Gülmekten tuş göremedik, maçı yine biz kazandık! | +laugh +win
Gülmekten tuş göremedik, maçı da verdik! | +laugh +loss
{c} ile karşı takımı ezdik, maç bizim! | +win -deaths_many -comeback
{c} ile sonuna kadar savaştım, maçı yine kaybettik! | +loss
Seri yapan adamı ben indirdim, ödülü de bana kaldı! | +shutdown
Ekip düştü, tek kaldım, işi yine ben bitirdim! | +clutch +shooter
{n} kişi peş peşe önüme çıktı, {n} kişi de yerde kaldı! | +fps_multi +shooter
{c} ile girdiğim maç burada, kimin haklı olduğuna siz karar verin!
Bu maçta ne olduysa bu kayıtta!
Çantayı doldurdum, sağ salim çıktım, bu ganimet artık benim! | +extract +shooter
Çanta doluydu, çıkış oradaydı, her şeyim gitti! | +extract_fail +shooter
""", kind="intro")
