"""The long video's titles without a style of your own (after 1.2.138): the modern, natural voice of the Shorts
(titles/modern.py) for a whole match, hand-written in 12 languages.

Before, a local model wrote them freely and a fixed pattern ("The best moments of my Kayle match") was often the first
one. Now code picks from these lines what the match PROVES (bankfacts.of_match: the match data, the game screen), the
model may only say which of them fits best, and the fixed pattern (longtext.PLAIN) is what is left when nothing is known.

A situation has up to six lines; a line with a slot is left out when its value isn't known:
  {c} your champion   {m} the multikill's name   {k} kills   {d} deaths   {q} something really said, clearly heard
  {s} what you stole from the other team ("We stole Baron"): only when it is known
Names stand where they need no ending; numbers where no plural changes with them ("Киллов: 21").
The line of a situation that isn't a title becomes the first sentence of the description.
"""

from __future__ import annotations

import hashlib

# the situations, the strongest first: (key, the proven facts it needs)
ORDER = (
    ("multi_win", {"penta", "win"}), ("multi_loss", {"penta", "loss"}), ("steal_win", {"steal", "win"}),
    ("comeback", {"comeback", "win"}), ("thrown", {"thrown", "loss"}), ("carry_loss", {"kills_many", "loss"}),
    ("carry_win", {"kills_many", "win"}), ("feed_win", {"deaths_many", "win"}), ("feed_loss", {"deaths_many", "loss"}),
    ("multi_loss", {"quadra", "loss"}), ("multi_win", {"quadra", "win"}), ("multi_loss", {"triple", "loss"}),
    ("multi_win", {"triple", "win"}), ("ace_win", {"ace", "win"}), ("ace_loss", {"ace", "loss"}), ("multi", {"penta"}),
    ("multi", {"quadra"}), ("multi", {"triple"}), ("win", {"win"}), ("loss", {"loss"}),
    # no result is known: what happened, and at the very end only who you played
    ("steal", {"steal"}), ("ace", {"ace"}), ("shutdown", {"shutdown"}), ("laugh", {"laugh"}), ("match", {"champ"}),
)
LOOSE = ("steal", "ace", "shutdown", "laugh", "match")
MULTI = {  # triple, quadra, penta
    "ru": ("трипл-килл", "квадракилл", "пентакилл"), "de": ("Triple Kill", "Quadra Kill", "Pentakill"), "ar": ("تريبل كيل", "كوادرا كيل", "بنتاكيل"), "zh": ("三杀", "四杀", "五杀"),
    "ja": ("トリプルキル", "クアドラキル", "ペンタキル"), "": ("triple kill", "quadra kill", "pentakill"),
}

STOLEN = {  # Baron, a dragon: a whole sentence, so no name needs an ending
    "en": ("We stole Baron", "We stole the dragon"), "tr": ("Baronu çaldık", "Ejderi çaldık"),
    "es": ("Robamos el Barón", "Robamos el dragón"), "pt": ("Roubamos o Barão", "Roubamos o dragão"),
    "de": ("Erst den Baron geklaut", "Erst den Drachen geklaut"), "fr": ("On vole le Baron", "On vole le dragon"),
    "hu": ("Elloptuk a Bárót", "Elloptuk a sárkányt"), "pl": ("Najpierw kradzież Barona", "Najpierw kradzież smoka"),
    "ru": ("Украли Барона", "Украли дракона"), "ar": ("سرقنا البارون", "سرقنا التنين"),
    "zh": ("先抢到大龙", "先抢到小龙"), "ja": ("バロンを横取り", "ドラゴンを横取り"),
}

LINES: dict[str, dict[str, tuple[str, ...]]] = {
    "en": {
        "multi_win": ("{m} with {c} and we took the game", "I got the {m} on {c}, then we finished it", "{m} and the win, what a game"),
        "multi_loss": ("{m} with {c} and we still lost", "How do you lose a game with a {m}?", "I got a {m} on {c} and it wasn't enough"),
        "multi": ("{m} with {c}, and the whole match around it", "The game where I got a {m} on {c}", "One fight, one {m}"),
        "steal_win": ("We stole it from them and won with {c}", "How did we get away with this steal?", "{s}, then we won the game"),
        "comeback": ("We were way behind with {c} and still won", "How did we come back from this?", "This game was lost until we turned it around"),
        "thrown": ("We were far ahead with {c} and threw it", "How did we lose this lead?", "We had this game and gave it back"),
        "carry_win": ("{k} kills with {c} and the win", "I got {k} kills on {c} and carried this one", "{k} kills, and yes, we won"),
        "carry_loss": ("{k} kills with {c} and we lost anyway", "What else can I do with {k} kills?", "I got {k} kills on {c}, they got the win"),
        "feed_win": ("I died {d} times with {c} and we won", "{d} deaths and a win, don't ask me how", "How did we win with {d} deaths on {c}?"),
        "feed_loss": ("{d} deaths with {c}, this was a rough one", "I died {d} times and it went how you think", "Nothing worked with {c} today: {d} deaths"),
        "ace_win": ("We aced them and won with {c}", "Their whole team went down and the game was ours", "The ace with {c} that came with a win"),
        "ace_loss": ("We aced them with {c} and still lost", "How do you lose after an ace?", "Their whole team went down and we lost anyway"),
        "win": ("We won this one with {c}", "{c} and the win we were playing for", "How did we win this one?", "We got the win in the end",
                "This is how we won it", "This one is ours with {c}"),
        "loss": ("We lost this one with {c}", "{c}, a whole match and no win", "Where did this game go wrong?", "We lost it in the end",
                "This is how we lost it", "No win this time with {c}"),
        "steal": ("We stole it from them with {c}", "How did this steal work?", "The steal in my {c} match"),
        "ace": ("We aced them with {c}", "Their whole team went down at once", "The {c} match where we aced them"),
        "shutdown": ("I ended their streak with {c}", "Their biggest player went down, the gold is mine", "The shutdown in my {c} match"),
        "laugh": ("We couldn't stop laughing in this {c} match", "How do you play when everybody is laughing?",
                "A {c} match with a lot of laughing",
                  "Nobody could stop laughing in this match", "This match was too funny to play seriously"),
        "match": ("I played {c}, and this is what happened", "What happened in this {c} match?",
                "This is how a match with {c} went", "One whole match with {c}"),
        "quote": ('"{q}" and we won it', '"{q}" and we lost it', '"{q}": my {c} match'),
    },
    "tr": {
        "multi_win": ("{c} ile {m} aldım, maçı da kazandık", "{m} geldi, {c} ile maçı bırakmadık", "{m} ve galibiyet aynı maçta"),
        "multi_loss": ("{c} ile {m} aldım, yine de kaybettik", "{m} aldığım maçı nasıl kaybettik?", "{c} ile {m} bile bu maça yetmedi"),
        "multi": ("{c} ile {m} aldığım maç", "Tek kavgada {m}, {c} ile", "{m} aldım, maçın tamamı burada"),
        "steal_win": ("{c} ile ellerinden çaldık, maçı kazandık", "Bunu çalıp maçı nasıl kazandık?", "{s}, maçı da aldık"),
        "comeback": ("{c} ile çok gerideydik, maçı çevirdik", "Bu maçı nasıl geri aldık?", "Gitti dediğimiz maçı geriden gelip aldık"),
        "thrown": ("{c} ile öndeydik, maçı elimizle verdik", "Bu farkı nasıl verdik?", "Kazanıyorduk, sonra hepsini geri verdik"),
        "carry_win": ("{c} ile {k} kill aldım, maçı kazandık", "{k} kill ve galibiyet, {c} ile güzel maçtı", "{k} kill aldım, bu sefer yetti"),
        "carry_loss": ("{c} ile {k} kill aldım, yine kaybettik", "{k} kill aldım, daha ne yapabilirdim?", "{k} kill bu maçı kurtarmaya yetmedi"),
        "feed_win": ("{c} ile {d} kere öldüm ama kazandık", "{d} kere ölüp bu maçı nasıl kazandık?", "{d} ölüm, bir galibiyet, {c} ile"),
        "feed_loss": ("{c} ile {d} kere öldüm, maç da gitti", "{d} ölüm, bu maç benim maçım değildi", "{c} ile hiçbir şey yolunda gitmedi: {d} ölüm"),
        "ace_win": ("{c} ile ace attık, maçı da aldık", "Rakip takımı sildik, maç bizim oldu", "{c} ile ace geldi, maç da bizde kaldı"),
        "ace_loss": ("{c} ile ace attık ama kaybettik", "Ace attığımız maçı nasıl kaybettik?", "Rakip takım tamamen düştü, biz yine kaybettik"),
        "win": ("{c} ile bu maçı kazandık", "{c} ile oynadım, maç bizim oldu", "Bu maçı nasıl kazandık?", "Maçın sonunda kazanan biz olduk",
                "İşte bu maçı böyle kazandık", "Bu maç bizim, {c} ile"),
        "loss": ("{c} ile bu maçı kaybettik", "{c} ile koca bir maç, sonu mağlubiyet", "Bu maç nerede elimizden gitti?", "Maçın sonunda kaybeden biz olduk",
                "İşte bu maçı böyle kaybettik", "{c} ile bu sefer kazanamadık"),
        "steal": ("{c} ile ellerinden çaldık", "Bunu nasıl çaldık?", "{c} maçında çaldığımız o an"),
        "ace": ("{c} ile ace attık", "Rakip takım bir anda yere düştü", "{c} ile ace attığımız maç"),
        "shutdown": ("{c} ile rakibin serisini bitirdim", "Seri yapan oyuncu düştü, altını bana kaldı", "{c} maçındaki o shutdown"),
        "laugh": ("{c} maçında gülmekten oynayamadık", "Herkes gülerken nasıl oynanır?", "{c} ile bol kahkahalı bir maç",
                  "Bu maçta gülmeyi bırakamadık", "Bu maçı ciddi oynamak mümkün değildi"),
        "match": ("{c} ile baştan sona bir maç", "Bu {c} maçında neler oldu?",
                "{c} ile bir maç böyle geçti", "Bu sefer {c} ile oynadım"),
        "quote": ('"{q}" ve maçı kazandık', '"{q}" ve maçı kaybettik', '"{q}": {c} ile bir maç'),
    },
    "es": {
        "multi_win": ("{m} con {c} y ganamos la partida", "Hice {m} con {c} y después cerramos la partida", "{m} y victoria en la misma partida"),
        "multi_loss": ("{m} con {c} y aun así perdimos", "¿Cómo se pierde una partida con {m}?", "Hice {m} con {c} y no bastó"),
        "multi": ("{m} con {c} y la partida entera", "La partida en la que hice {m} con {c}", "Una pelea y {m}"),
        "steal_win": ("Se lo robamos y ganamos con {c}", "¿Cómo nos salió este robo?", "{s} y después ganamos"),
        "comeback": ("Íbamos muy por detrás con {c} y ganamos", "¿Cómo remontamos esta partida?", "La dábamos por perdida y la remontamos"),
        "thrown": ("Íbamos muy por delante con {c} y la tiramos", "¿Cómo perdimos esta ventaja?", "La teníamos ganada y la regalamos"),
        "carry_win": ("{k} kills con {c} y victoria", "Saqué {k} kills con {c} y ganamos", "{k} kills, y esta vez sí ganamos"),
        "carry_loss": ("{k} kills con {c} y perdimos igual", "¿Qué más puedo hacer con {k} kills?", "Saqué {k} kills con {c} y ganaron ellos"),
        "feed_win": ("Morí {d} veces con {c} y ganamos", "{d} muertes y victoria, no me preguntes cómo", "¿Cómo ganamos con {d} muertes?"),
        "feed_loss": ("{d} muertes con {c}, no era mi día", "Morí {d} veces y perdimos, normal", "Hoy no me salió nada con {c}: {d} muertes"),
        "ace_win": ("Hicimos ace con {c} y ganamos", "Cayó todo su equipo y la partida fue nuestra", "Ace y victoria con {c}"),
        "ace_loss": ("Hicimos ace con {c} y perdimos", "¿Cómo se pierde después de un ace?", "Cayó todo su equipo y perdimos igual"),
        "win": ("Ganamos esta con {c}", "{c} y la victoria que buscábamos", "¿Cómo ganamos esta partida?", "Al final la partida fue nuestra",
                "Así ganamos esta partida", "Esta es nuestra con {c}"),
        "loss": ("Perdimos esta con {c}", "{c}, una partida entera y sin victoria", "¿Dónde se nos fue esta partida?", "Al final la partida fue de ellos",
                "Así perdimos esta partida", "Esta vez no ganamos con {c}"),
        "steal": ("Se lo robamos con {c}", "¿Cómo salió este robo?", "El robo de mi partida con {c}"),
        "ace": ("Hicimos ace con {c}", "Cayó todo su equipo de golpe", "La partida con {c} en la que hicimos ace"),
        "shutdown": ("Corté su racha con {c}", "Cayó su jugador más fuerte y el oro es mío", "El shutdown de mi partida con {c}"),
        "laugh": ("No paramos de reír en esta partida con {c}", "¿Cómo se juega cuando todos se ríen?", "Una partida con {c} y muchas risas",
                  "En esta partida nadie paraba de reír", "Imposible jugar esta partida en serio"),
        "match": ("Jugué con {c} y pasó esto", "¿Qué pasó en esta partida con {c}?", "Así fue una partida con {c}", "Una partida entera con {c}"),
        "quote": ('"{q}" y ganamos', '"{q}" y perdimos', '"{q}": mi partida con {c}'),
    },
    "pt": {
        "multi_win": ("{m} com {c} e ganhamos a partida", "Fiz {m} com {c} e depois fechamos o jogo", "{m} e vitória na mesma partida"),
        "multi_loss": ("{m} com {c} e mesmo assim perdemos", "Como se perde uma partida com {m}?", "Fiz {m} com {c} e não foi suficiente"),
        "multi": ("{m} com {c} e a partida inteira", "A partida em que fiz {m} com {c}", "Uma luta e {m}"),
        "steal_win": ("Roubamos deles e ganhamos com {c}", "Como esse roubo deu certo?", "{s} e depois ganhamos"),
        "comeback": ("Estávamos muito atrás com {c} e viramos", "Como viramos essa partida?", "Essa estava perdida até a gente virar"),
        "thrown": ("Estávamos muito na frente com {c} e entregamos", "Como perdemos essa vantagem?", "A partida era nossa e a gente devolveu"),
        "carry_win": ("{k} kills com {c} e vitória", "Peguei {k} kills com {c} e ganhamos", "{k} kills, e dessa vez ganhamos"),
        "carry_loss": ("{k} kills com {c} e perdemos do mesmo jeito", "O que mais eu faço com {k} kills?", "Peguei {k} kills com {c} e eles ganharam"),
        "feed_win": ("Morri {d} vezes com {c} e ganhamos", "{d} mortes e vitória, não me pergunte como", "Como ganhamos com {d} mortes?"),
        "feed_loss": ("{d} mortes com {c}, não era meu dia", "Morri {d} vezes e perdemos, normal", "Hoje nada funcionou com {c}: {d} mortes"),
        "ace_win": ("Fizemos ace com {c} e ganhamos", "Caiu o time inteiro deles e a partida foi nossa", "Ace e vitória com {c}"),
        "ace_loss": ("Fizemos ace com {c} e perdemos", "Como se perde depois de um ace?", "O time inteiro deles caiu e perdemos mesmo assim"),
        "win": ("Ganhamos essa com {c}", "{c} e a vitória que a gente queria", "Como ganhamos essa partida?", "No fim a partida foi nossa",
                "Foi assim que ganhamos", "Essa é nossa, com {c}"),
        "loss": ("Perdemos essa com {c}", "{c}, uma partida inteira e nada de vitória", "Onde essa partida escapou?", "No fim a partida foi deles",
                "Foi assim que perdemos", "Dessa vez não ganhamos com {c}"),
        "steal": ("Roubamos deles com {c}", "Como esse roubo deu certo?", "O roubo da minha partida com {c}"),
        "ace": ("Fizemos ace com {c}", "O time inteiro deles caiu de uma vez", "A partida com {c} em que fizemos ace"),
        "shutdown": ("Acabei com a sequência deles com {c}", "O jogador mais forte deles caiu e o ouro é meu",
                "O shutdown da minha partida com {c}"),
        "laugh": ("Não paramos de rir nessa partida com {c}", "Como se joga com todo mundo rindo?", "Uma partida com {c} e muita risada",
                  "Nessa partida ninguém parava de rir", "Impossível jogar essa partida a sério"),
        "match": ("Joguei com {c} e aconteceu isso", "O que aconteceu nessa partida com {c}?",
                "Foi assim uma partida com {c}", "Uma partida inteira com {c}"),
        "quote": ('"{q}" e ganhamos', '"{q}" e perdemos', '"{q}": minha partida com {c}'),
    },
    "de": {
        "multi_win": ("{m} mit {c} und wir gewinnen", "Ich hole den {m} mit {c}, danach machen wir zu", "{m} und Sieg in einem Match"),
        "multi_loss": ("{m} mit {c} und wir verlieren trotzdem", "Wie verliert man ein Match mit {m}?", "{m} mit {c}, gereicht hat es nicht"),
        "multi": ("{m} mit {c} und das ganze Match dazu", "Das Match mit meinem {m} auf {c}", "Ein Kampf, ein {m}"),
        "steal_win": ("Wir klauen es ihnen und gewinnen mit {c}", "Wie hat dieser Steal geklappt?", "{s}, dann gewonnen"),
        "comeback": ("Wir lagen weit hinten mit {c} und gewinnen noch", "Wie haben wir das noch gedreht?", "Das Match war weg, dann haben wir es gedreht"),
        "thrown": ("Wir lagen weit vorne mit {c} und haben es hergegeben", "Wie haben wir diesen Vorsprung verloren?", "Das Match war unser und wir verschenken es"),
        "carry_win": ("{k} Kills mit {c} und der Sieg", "Ich hole {k} Kills mit {c} und wir gewinnen", "{k} Kills und diesmal reicht es"),
        "carry_loss": ("{k} Kills mit {c} und trotzdem verloren", "Was soll ich mit {k} Kills noch machen?", "Ich hole {k} Kills mit {c}, sie holen den Sieg"),
        "feed_win": ("Ich sterbe {d} Mal mit {c} und wir gewinnen", "{d} Tode und ein Sieg, frag nicht wie", "Wie gewinnen wir mit {d} Toden?"),
        "feed_loss": ("{d} Tode mit {c}, das war nicht mein Tag", "Ich sterbe {d} Mal und so lief es dann auch", "Mit {c} ging heute nichts: {d} Tode"),
        "ace_win": ("Ace mit {c} und wir gewinnen", "Ihr ganzes Team fällt und das Match gehört uns", "Ace und Sieg mit {c}"),
        "ace_loss": ("Ace mit {c} und trotzdem verloren", "Wie verliert man nach einem Ace?", "Ihr ganzes Team fällt und wir verlieren trotzdem"),
        "win": ("Wir gewinnen dieses Match mit {c}", "{c} und der Sieg, den wir wollten", "Wie haben wir das gewonnen?", "Am Ende gehört das Match uns",
                "So haben wir das gewonnen", "Das hier gehört uns, mit {c}"),
        "loss": ("Dieses Match mit {c} verlieren wir", "{c}, ein ganzes Match und kein Sieg", "Wo ist uns dieses Match entglitten?", "Am Ende gehört das Match ihnen",
                "So haben wir das verloren", "Diesmal kein Sieg mit {c}"),
        "steal": ("Wir klauen es ihnen mit {c}", "Wie hat dieser Steal geklappt?", "Der Steal in meinem Match mit {c}"),
        "ace": ("Wir holen den Ace mit {c}", "Ihr ganzes Team fällt auf einmal", "Das Match mit {c} und unserem Ace"),
        "shutdown": ("Ich beende ihre Serie mit {c}", "Ihr stärkster Spieler fällt, das Gold gehört mir", "Der Shutdown in meinem Match mit {c}"),
        "laugh": ("Wir lachen das ganze Match mit {c}", "Wie spielt man, wenn alle lachen?", "Ein Match mit {c} und viel Gelächter",
                  "In diesem Match hört keiner auf zu lachen", "Dieses Match kann man nicht ernst spielen"),
        "match": ("Ich spiele {c}, und das ist passiert", "Was ist in diesem Match mit {c} passiert?",
                "So lief ein Match mit {c}", "Ein ganzes Match mit {c}"),
        "quote": ('"{q}" und wir gewinnen', '"{q}" und wir verlieren', '"{q}": mein Match mit {c}'),
    },
    "fr": {
        "multi_win": ("{m} avec {c} et on gagne la partie", "Je fais le {m} avec {c}, puis on termine", "{m} et victoire dans la même partie"),
        "multi_loss": ("{m} avec {c} et on perd quand même", "Comment perdre une partie avec un {m} ?", "{m} avec {c}, et ça n'a pas suffi"),
        "multi": ("{m} avec {c} et toute la partie autour", "La partie où je fais un {m} avec {c}", "Un combat, un {m}"),
        "steal_win": ("On leur vole et on gagne avec {c}", "Comment ce vol est passé ?", "{s}, puis on gagne"),
        "comeback": ("On était loin derrière avec {c} et on gagne", "Comment on a retourné cette partie ?", "La partie était perdue, puis on l'a retournée"),
        "thrown": ("On était loin devant avec {c} et on l'a donnée", "Comment on a perdu cette avance ?", "La partie était à nous et on l'a rendue"),
        "carry_win": ("{k} kills avec {c} et la victoire", "Je prends {k} kills avec {c} et on gagne", "{k} kills, et cette fois on gagne"),
        "carry_loss": ("{k} kills avec {c} et on perd quand même", "Que faire de plus avec {k} kills ?", "Je prends {k} kills avec {c}, ils prennent la victoire"),
        "feed_win": ("Je meurs {d} fois avec {c} et on gagne", "{d} morts et une victoire, ne me demande pas comment", "Comment on gagne avec {d} morts ?"),
        "feed_loss": ("{d} morts avec {c}, ce n'était pas mon jour", "Je meurs {d} fois et on perd, logique", "Rien ne marche avec {c} : {d} morts"),
        "ace_win": ("Ace avec {c} et on gagne", "Toute leur équipe tombe et la partie est à nous", "Ace et victoire avec {c}"),
        "ace_loss": ("Ace avec {c} et on perd quand même", "Comment perdre après un ace ?", "Toute leur équipe tombe et on perd quand même"),
        "win": ("On gagne celle-ci avec {c}", "{c} et la victoire qu'on voulait", "Comment on a gagné cette partie ?", "À la fin, la partie est à nous",
                "Voilà comment on a gagné", "Celle-ci est à nous, avec {c}"),
        "loss": ("On perd celle-ci avec {c}", "{c}, toute une partie et pas de victoire", "Où est-ce qu'on a perdu cette partie ?", "À la fin, la partie est à eux",
                "Voilà comment on a perdu", "Pas de victoire cette fois avec {c}"),
        "steal": ("On leur vole avec {c}", "Comment ce vol est passé ?", "Le vol de ma partie avec {c}"),
        "ace": ("On fait l'ace avec {c}", "Toute leur équipe tombe d'un coup", "La partie avec {c} où on fait l'ace"),
        "shutdown": ("Je coupe leur série avec {c}", "Leur joueur le plus fort tombe, l'or est à moi", "Le shutdown de ma partie avec {c}"),
        "laugh": ("On n'arrête pas de rire dans cette partie avec {c}", "Comment jouer quand tout le monde rit ?",
                "Une partie avec {c} et beaucoup de rires",
                  "Dans cette partie, personne n'arrête de rire", "Impossible de jouer cette partie sérieusement"),
        "match": ("Je joue {c}, et voilà ce qui arrive", "Que se passe-t-il dans cette partie avec {c} ?",
                "Voilà comment s'est passée une partie avec {c}", "Une partie entière avec {c}"),
        "quote": ('"{q}" et on gagne', '"{q}" et on perd', '"{q}" : ma partie avec {c}'),
    },
    "hu": {
        "multi_win": ("{m} {c} hőssel, és megnyertük a meccset", "Meglett a {m} {c} hőssel, aztán lezártuk", "{m} és győzelem egy meccsen"),
        "multi_loss": ("{m} {c} hőssel, és mégis kikaptunk", "Hogy lehet így elveszíteni egy meccset? {m} volt", "{c} hőssel {m}, de ez sem volt elég"),
        "multi": ("{m} {c} hőssel, és a teljes meccs", "A meccs, ahol {m} jött össze {c} hőssel", "Egy harc, egy {m}"),
        "steal_win": ("Elloptuk tőlük, és nyertünk {c} hőssel", "Hogy jött össze ez a lopás?", "{s}, aztán megnyertük"),
        "comeback": ("Nagyon le voltunk maradva {c} hőssel, de nyertünk", "Hogy fordítottuk meg ezt a meccset?", "Ez a meccs már elúszott, aztán megfordítottuk"),
        "thrown": ("Nagyon vezettünk {c} hőssel, és elszórtuk", "Hogy adtuk ki ezt az előnyt?", "A miénk volt ez a meccs, és visszaadtuk"),
        "carry_win": ("{k} kill {c} hőssel és győzelem", "{k} killt szedtem {c} hőssel, és nyertünk", "{k} kill, és ezúttal nyertünk is"),
        "carry_loss": ("{k} kill {c} hőssel, és mégis kikaptunk", "Mit tehetnék még {k} kill után?", "{k} killem volt {c} hőssel, ők nyertek"),
        "feed_win": ("{d} halál {c} hőssel, és mégis nyertünk", "{d} halál és egy győzelem, ne kérdezd, hogyan", "Hogy nyertünk {d} halállal?"),
        "feed_loss": ("{d} halál {c} hőssel, ez nem az én napom volt", "{d} halál, és a meccs is úgy ment", "Ma semmi nem ment {c} hőssel: {d} halál"),
        "ace_win": ("Ace {c} hőssel, és megnyertük", "Elesett az egész csapatuk, és a miénk lett a meccs", "Ace és győzelem {c} hőssel"),
        "ace_loss": ("Ace {c} hőssel, és mégis kikaptunk", "Hogy lehet kikapni egy ace után?", "Elesett az egész csapatuk, és mi kaptunk ki"),
        "win": ("Ezt megnyertük {c} hőssel", "{c} és a győzelem, amit akartunk", "Hogy nyertük meg ezt a meccset?", "A végén a miénk lett a meccs",
                "Így nyertük meg ezt a meccset", "Ez a miénk {c} hőssel"),
        "loss": ("Ezt elveszítettük {c} hőssel", "{c}, egy teljes meccs, győzelem nélkül", "Hol ment el ez a meccs?", "A végén az övék lett a meccs",
                "Így veszítettük el ezt a meccset", "Ezúttal nem nyertünk {c} hőssel"),
        "steal": ("Elloptuk tőlük {c} hőssel", "Hogy jött össze ez a lopás?", "A lopás a meccsemből {c} hőssel"),
        "ace": ("Ace {c} hőssel", "Az egész csapatuk egyszerre esett el", "A meccs {c} hőssel, ahol ace lett"),
        "shutdown": ("Véget vetettem a sorozatuknak {c} hőssel", "Elesett a legerősebb játékosuk, az arany az enyém",
                "A shutdown a meccsemből {c} hőssel"),
        "laugh": ("Végignevettük ezt a meccset {c} hőssel", "Hogy lehet játszani, ha mindenki nevet?", "Egy meccs {c} hőssel és sok nevetéssel",
                  "Ezen a meccsen senki sem bírta abbahagyni a nevetést", "Ezt a meccset nem lehetett komolyan játszani"),
        "match": ("{c} hőssel játszottam, és ez történt", "Mi történt ezen a meccsen {c} hőssel?",
                "Így ment egy meccs {c} hőssel", "Egy teljes meccs {c} hőssel"),
        "quote": ('"{q}", és nyertünk', '"{q}", és kikaptunk', '"{q}": egy meccs {c} hőssel'),
    },
    "pl": {
        "multi_win": ("{m} na {c} i wygrywamy mecz", "Jest {m} na {c}, potem zamykamy grę", "{m} i wygrana w jednym meczu"),
        "multi_loss": ("{m} na {c} i mimo to przegrywamy", "Jak można przegrać mecz z {m}?", "{m} na {c} i to nie wystarczyło"),
        "multi": ("{m} na {c} i cały mecz dookoła", "Mecz, w którym wpadł {m} na {c}", "Jedna walka i {m}"),
        "steal_win": ("Kradniemy im to i wygrywamy na {c}", "Jak ta kradzież się udała?", "{s}, potem wygrana"),
        "comeback": ("Byliśmy daleko z tyłu na {c} i wygraliśmy", "Jak odwróciliśmy ten mecz?", "Ten mecz był przegrany, a jednak go odwróciliśmy"),
        "thrown": ("Mieliśmy dużą przewagę na {c} i ją oddaliśmy", "Jak straciliśmy tę przewagę?", "Ten mecz był nasz i sami go oddaliśmy"),
        "carry_win": ("Killi na {c}: {k}, i mamy wygraną", "{c}, licznik killi: {k}, mecz wygrany", "Licznik killi: {k}, i tym razem wygrana"),
        "carry_loss": ("Killi na {c}: {k}, a my przegrywamy", "Licznik killi: {k}. Co jeszcze mogę zrobić?", "{c}, licznik killi: {k}, a wygrali oni"),
        "feed_win": ("{d} śmierci na {c} i wygrywamy", "{d} śmierci i wygrana, nie pytaj jak", "Jak wygraliśmy przy {d} śmierciach?"),
        "feed_loss": ("{d} śmierci na {c}, to nie był mój dzień", "{d} śmierci i mecz poszedł tak samo", "Dziś nic nie szło na {c}: {d} śmierci"),
        "ace_win": ("Robimy ace na {c} i wygrywamy", "Padła cała ich drużyna i mecz jest nasz", "Ace i wygrana na {c}"),
        "ace_loss": ("Robimy ace na {c} i przegrywamy", "Jak można przegrać po ace?", "Padła cała ich drużyna, a i tak przegrywamy"),
        "win": ("Ten mecz na {c} wygrywamy", "{c} i wygrana, o którą graliśmy", "Jak wygraliśmy ten mecz?", "Na koniec mecz jest nasz",
                "Tak wygraliśmy ten mecz", "Ten jest nasz, na {c}"),
        "loss": ("Ten mecz na {c} przegrywamy", "{c}, cały mecz i bez wygranej", "Gdzie uciekł nam ten mecz?", "Na koniec mecz jest ich",
                "Tak przegraliśmy ten mecz", "Tym razem bez wygranej na {c}"),
        "steal": ("Kradniemy im to na {c}", "Jak ta kradzież się udała?", "Kradzież z mojego meczu na {c}"),
        "ace": ("Robimy ace na {c}", "Cała ich drużyna padła naraz", "Mecz na {c}, w którym zrobiliśmy ace"),
        "shutdown": ("Kończę ich serię na {c}", "Padł ich najmocniejszy gracz, złoto jest moje", "Shutdown z mojego meczu na {c}"),
        "laugh": ("Śmiejemy się cały ten mecz na {c}", "Jak grać, kiedy wszyscy się śmieją?", "Mecz na {c} i dużo śmiechu",
                  "W tym meczu nikt nie przestaje się śmiać", "Tego meczu nie dało się grać na poważnie"),
        "match": ("Gram na {c} i dzieje się to", "Co się stało w tym meczu na {c}?", "Tak wyglądał mecz na {c}", "Cały mecz na {c}"),
        "quote": ('"{q}" i wygrywamy', '"{q}" i przegrywamy', '"{q}": mój mecz na {c}'),
    },
    "ru": {
        "multi_win": ("{m} на {c}, и мы выиграли матч", "Сначала {m} на {c}, потом конец матча за нами", "{m} и победа в одном матче"),
        "multi_loss": ("{m} на {c}, и мы всё равно проиграли", "Как проиграть матч, где у тебя {m}?", "{m} на {c}, и этого не хватило"),
        "multi": ("{m} на {c} и весь матч целиком", "Матч, где у меня {m} на {c}", "Одна драка и {m}"),
        "steal_win": ("Украли у них и выиграли на {c}", "Как у нас получилась эта кража?", "{s}, потом выиграли"),
        "comeback": ("Сильно отставали на {c} и всё же выиграли", "Как мы вытащили этот матч?", "Матч был проигран, а мы его вытащили"),
        "thrown": ("Сильно вели на {c} и всё отдали", "Как мы потеряли такое преимущество?", "Матч был наш, и мы сами его отдали"),
        "carry_win": ("Киллов на {c}: {k}, и победа", "{c}, киллов: {k}, матч за нами", "Киллов: {k}, и в этот раз мы выиграли"),
        "carry_loss": ("Киллов на {c}: {k}, а мы проиграли", "Киллов: {k}. Что ещё я могу сделать?", "{c}, киллов: {k}, а победа у них"),
        "feed_win": ("Смертей на {c}: {d}, и мы выиграли", "Смертей: {d}, и всё равно победа", "Как мы выиграли? Смертей у меня {d}"),
        "feed_loss": ("Смертей на {c}: {d}, не мой день", "Смертей: {d}, и матч прошёл так же", "Сегодня на {c} не шло ничего, смертей: {d}"),
        "ace_win": ("Сделали эйс на {c} и выиграли", "Легла вся их команда, и матч наш", "Эйс и победа на {c}"),
        "ace_loss": ("Сделали эйс на {c} и проиграли", "Как проиграть после эйса?", "Вся их команда легла, а проиграли мы"),
        "win": ("Этот матч на {c} мы выиграли", "{c} и победа, за которой мы шли", "Как мы выиграли этот матч?", "В конце матч остался за нами",
                "Вот так мы выиграли этот матч", "Этот матч наш, на {c}"),
        "loss": ("Этот матч на {c} мы проиграли", "{c}, целый матч и без победы", "Где мы упустили этот матч?", "В конце матч остался за ними",
                "Вот так мы проиграли этот матч", "В этот раз без победы на {c}"),
        "steal": ("Украли у них на {c}", "Как получилась эта кража?", "Кража в моём матче на {c}"),
        "ace": ("Сделали эйс на {c}", "Вся их команда легла разом", "Матч на {c}, где мы сделали эйс"),
        "shutdown": ("Прерываю их серию на {c}", "Их самый сильный игрок упал, золото моё", "Шатдаун в моём матче на {c}"),
        "laugh": ("Смеёмся весь этот матч на {c}", "Как играть, когда все смеются?", "Матч на {c} и много смеха",
                  "В этом матче никто не может перестать смеяться", "Этот матч невозможно играть серьёзно"),
        "match": ("Играю на {c}, и вот что вышло", "Что случилось в этом матче на {c}?", "Вот так прошёл матч на {c}", "Целый матч на {c}"),
        "quote": ('"{q}", и мы выиграли', '"{q}", и мы проиграли', '"{q}": мой матч на {c}'),
    },
    "ar": {
        "multi_win": ("{m} مع {c} وفزنا بالمباراة", "حققت {m} مع {c} ثم أنهينا المباراة", "{m} وفوز في مباراة واحدة"),
        "multi_loss": ("{m} مع {c} ومع ذلك خسرنا", "كيف نخسر مباراة فيها {m}؟", "حققت {m} مع {c} ولم يكن كافيا"),
        "multi": ("{m} مع {c} والمباراة كاملة", "المباراة التي حققت فيها {m} مع {c}", "معركة واحدة و{m}"),
        "steal_win": ("سرقناها منهم وفزنا مع {c}", "كيف نجحت هذه السرقة؟", "{s} ثم فزنا"),
        "comeback": ("كنا متأخرين كثيرا مع {c} ثم فزنا", "كيف عدنا في هذه المباراة؟", "كانت المباراة ضائعة ثم قلبناها"),
        "thrown": ("كنا متقدمين كثيرا مع {c} وضيعناها", "كيف ضاع منا هذا التقدم؟", "كانت المباراة لنا وأعدناها لهم"),
        "carry_win": ("{k} كيل مع {c} وفوز", "أخذت {k} كيل مع {c} وفزنا", "{k} كيل وهذه المرة فزنا"),
        "carry_loss": ("{k} كيل مع {c} وخسرنا", "ماذا أفعل أكثر من {k} كيل؟", "أخذت {k} كيل مع {c} وهم فازوا"),
        "feed_win": ("مرات موتي {d} مع {c} وفزنا", "مرات موتي {d} وفزنا رغم ذلك", "كيف فزنا ومرات موتي {d}؟"),
        "feed_loss": ("مرات موتي {d} مع {c}، لم يكن يومي", "مرات موتي {d} والمباراة ذهبت معها", "لم ينجح شيء اليوم مع {c}، مرات موتي {d}"),
        "ace_win": ("أسقطنا الفريق كله مع {c} وفزنا", "سقط فريقهم كله والمباراة لنا", "آيس وفوز مع {c}"),
        "ace_loss": ("أسقطنا الفريق كله مع {c} وخسرنا", "كيف نخسر بعد آيس؟", "سقط فريقهم كله ونحن من خسر"),
        "win": ("فزنا بهذه المباراة مع {c}", "{c} والفوز الذي أردناه", "كيف فزنا بهذه المباراة؟", "في النهاية كانت المباراة لنا",
                "هكذا فزنا بهذه المباراة", "هذه المباراة لنا مع {c}"),
        "loss": ("خسرنا هذه المباراة مع {c}", "{c} ومباراة كاملة بلا فوز", "أين ضاعت منا هذه المباراة؟", "في النهاية كانت المباراة لهم",
                "هكذا خسرنا هذه المباراة", "لا فوز هذه المرة مع {c}"),
        "steal": ("سرقناها منهم مع {c}", "كيف نجحت هذه السرقة؟", "السرقة في مباراتي مع {c}"),
        "ace": ("أسقطنا الفريق كله مع {c}", "سقط فريقهم كله دفعة واحدة", "مباراة {c} التي أسقطنا فيها الفريق كله"),
        "shutdown": ("أوقفت سلسلتهم مع {c}", "سقط أقوى لاعب عندهم والذهب لي", "الشات داون في مباراتي مع {c}"),
        "laugh": ("لم نتوقف عن الضحك في مباراة {c}", "كيف نلعب والجميع يضحك؟", "مباراة مع {c} وضحك كثير",
                  "في هذه المباراة لم يتوقف أحد عن الضحك", "لا يمكن لعب هذه المباراة بجدية"),
        "match": ("لعبت مع {c} وهذا ما حدث", "ماذا حدث في مباراة {c}؟", "هكذا كانت مباراة مع {c}", "مباراة كاملة مع {c}"),
        "quote": ('"{q}" وفزنا', '"{q}" وخسرنا', '"{q}": مباراتي مع {c}'),
    },
    "zh": {
        "multi_win": ("{c} 拿到{m}，这局也赢了", "先用 {c} 拿{m}，再把比赛结束", "{m}和胜利都在这一局"),
        "multi_loss": ("{c} 拿到{m}，还是输了", "拿了{m}的比赛怎么还能输？", "用 {c} 打出{m}，可还是不够"),
        "multi": ("{c} 在这局拿到{m}", "一波团战打出{m}", "我用 {c} 拿{m}的那一局"),
        "steal_win": ("用 {c} 抢到手，这局赢了", "这一抢是怎么成功的？", "{s}，再赢下比赛"),
        "comeback": ("{c} 这局大劣势，最后赢了", "这局我们是怎么翻盘的？", "本来已经输了的一局，被我们翻了回来"),
        "thrown": ("{c} 这局大优势，结果送回去了", "这么大的优势是怎么丢的？", "本来是我们的比赛，自己送掉了"),
        "carry_win": ("{c} 拿了 {k} 个人头，赢了", "我用 {c} 拿 {k} 个人头带赢这局", "{k} 个人头，这次真的赢了"),
        "carry_loss": ("{c} 拿了 {k} 个人头，还是输了", "{k} 个人头了，我还能做什么？", "我用 {c} 拿 {k} 个人头，赢的却是他们"),
        "feed_win": ("{c} 死了 {d} 次，我们赢了", "死了 {d} 次还能赢，别问我怎么做到的", "死 {d} 次，这局是怎么赢的？"),
        "feed_loss": ("{c} 死了 {d} 次，今天不在状态", "死了 {d} 次，比赛也跟着没了", "今天 {c} 什么都不顺：死了 {d} 次"),
        "ace_win": ("{c} 这局打出团灭，赢了", "对面全倒，这局归我们", "用 {c} 打出团灭，拿下这局"),
        "ace_loss": ("{c} 这局打出团灭，还是输了", "团灭了对面怎么还会输？", "对面全倒了，输的却是我们"),
        "win": ("用 {c} 赢下了这一局", "{c} 这局，胜利是我们的", "这局我们是怎么赢的？", "到最后，赢的是我们",
                "这局我们就是这样赢的", "{c} 的这一局归我们"),
        "loss": ("用 {c} 输掉了这一局", "{c} 打满一整局，没能赢下来", "这局是从哪里开始丢的？", "到最后，赢的是对面",
                "这局我们就是这样输的", "这次用 {c} 没能赢"),
        "steal": ("用 {c} 从他们手里抢走了", "这一抢是怎么成功的？", "我这局 {c} 的那一抢"),
        "ace": ("{c} 这局我们打出团灭", "对面一下子全倒了", "我们打出团灭的那局 {c}"),
        "shutdown": ("我用 {c} 终结了他们的连杀", "对面最肥的人倒了，赏金归我", "我这局 {c} 的那次终结"),
        "laugh": ("这局 {c} 我们笑个不停", "大家都在笑，这还怎么打？", "笑声很多的一局 {c}",
                  "这一局谁都停不下笑声", "这一局根本没法认真打"),
        "match": ("我玩了一局 {c}，结果是这样", "这局 {c} 发生了什么？", "一局 {c} 就是这样打的", "完整的一局 {c}"),
        "quote": ("「{q}」然后我们赢了", "「{q}」然后我们输了", "「{q}」我的 {c} 这一局"),
    },
    "ja": {
        "multi_win": ("{c}で{m}、そのまま試合も勝ち", "{c}で{m}を取って試合を決めた", "{m}も勝ちも取れた試合"),
        "multi_loss": ("{c}で{m}したのに負けた", "{m}を取った試合をどうして落とした？", "{c}の{m}でも足りなかった"),
        "multi": ("{c}で{m}を取った試合", "一回の集団戦で{m}", "{c}の{m}、試合をまるごと"),
        "steal_win": ("{c}の試合、横取りして勝った", "この横取りはどうして通った？", "{s}、それから勝ち"),
        "comeback": ("{c}で大差から逆転勝ち", "この試合、どうやってひっくり返した？", "もう負けだと思った試合を逆転した"),
        "thrown": ("{c}で大差をつけて、そこから負けた", "このリードをどうして失った？", "勝っていた試合を自分たちで手放した"),
        "carry_win": ("{c}で{k}キル、試合も勝ち", "{c}で{k}キル取って勝った試合", "{k}キル、今回はちゃんと勝った"),
        "carry_loss": ("{c}で{k}キル取ったのに負けた", "{k}キル取って、あと何をすればいい？", "{c}で{k}キル、勝ったのは相手"),
        "feed_win": ("{c}で{d}デス、それでも勝った", "{d}デスで勝てた理由は自分でもわからない", "{d}デスしてどうして勝てた？"),
        "feed_loss": ("{c}で{d}デス、今日はだめだった", "{d}デス、試合もそのまま負け", "{c}が何もうまくいかない日、{d}デス"),
        "ace_win": ("{c}でエース、そのまま勝ち", "相手が全員倒れて、試合も勝ち", "{c}でエースを取って勝った試合"),
        "ace_loss": ("{c}でエースを取ったのに負けた", "エースの後でどうして負ける？", "相手が全員倒れたのに、負けたのはこっち"),
        "win": ("{c}でこの試合に勝った", "{c}の試合、勝ったのはこっち", "この試合、どうやって勝った？", "最後に勝ったのはこっち",
                "この試合はこうして勝った", "{c}のこの試合はもらった"),
        "loss": ("{c}でこの試合に負けた", "{c}で一試合、勝ちには届かなかった", "この試合、どこで落とした？", "最後に勝ったのは相手",
                "この試合はこうして負けた", "今回は{c}で勝てなかった"),
        "steal": ("{c}で横取りした", "この横取りはどうして通った？", "{c}の試合、あの横取り"),
        "ace": ("{c}でエースを取った", "相手が一気に全員倒れた", "{c}でエースを取った試合"),
        "shutdown": ("{c}で相手の連続キルを止めた", "一番育った相手が倒れて、ゴールドはこっち", "{c}の試合、あのシャットダウン"),
        "laugh": ("{c}の試合、笑いが止まらない", "みんな笑っていて、どうやって戦う？", "笑いだらけの{c}の試合",
                  "この試合、誰も笑いを止められない", "この試合は真面目にやるのが無理だった"),
        "match": ("{c}を使ったらこうなった", "{c}のこの試合で何があった？", "{c}の試合はこんな感じだった", "{c}で一試合まるごと"),
        "quote": ("「{q}」で勝った試合", "「{q}」で負けた試合", "「{q}」{c}の試合"),
    },
}
# the second sentence of the description: the numbers of the match, only when the recording saw it from start to end
SCORE = {
    "en": "My score with {c}: {k}/{d}/{a}.", "tr": "{c} ile skorum: {k}/{d}/{a}.", "es": "Mi marcador con {c}: {k}/{d}/{a}.",
    "pt": "Meu placar com {c}: {k}/{d}/{a}.", "de": "Mein Score mit {c}: {k}/{d}/{a}.", "fr": "Mon score avec {c} : {k}/{d}/{a}.",
    "hu": "Az eredményem {c} hőssel: {k}/{d}/{a}.", "pl": "Mój wynik na {c}: {k}/{d}/{a}.", "ru": "Мой счёт на {c}: {k}/{d}/{a}.",
    "ar": "نتيجتي مع {c}: {k}/{d}/{a}.", "zh": "我的 {c} 战绩：{k}/{d}/{a}。", "ja": "{c}のスコアは{k}/{d}/{a}。",
}
# the same when your champion's name is already there
SCORE_SHORT = {
    "en": "My score: {k}/{d}/{a}.", "tr": "Skorum: {k}/{d}/{a}.", "es": "Mi marcador: {k}/{d}/{a}.", "pt": "Meu placar: {k}/{d}/{a}.",
    "de": "Mein Score: {k}/{d}/{a}.", "fr": "Mon score : {k}/{d}/{a}.", "hu": "Az eredményem: {k}/{d}/{a}.",
    "pl": "Mój wynik: {k}/{d}/{a}.", "ru": "Мой счёт: {k}/{d}/{a}.", "ar": "نتيجتي: {k}/{d}/{a}.", "zh": "我的战绩：{k}/{d}/{a}。",
    "ja": "スコアは{k}/{d}/{a}。",
}
# the last one: only for the shortened video
CUT = {
    "en": "I cut out the quiet parts and the waiting, the good moments stayed in.",
    "tr": "Sessiz kısımları ve beklemeleri çıkardım, güzel anlar kaldı.",
    "es": "Quité los silencios y las esperas, y dejé los buenos momentos.",
    "pt": "Tirei as partes em silêncio e as esperas, ficaram os bons momentos.",
    "de": "Stille Stellen und Wartezeiten sind raus, die guten Momente sind drin.",
    "fr": "J'ai enlevé les silences et les attentes, les bons moments sont restés.",
    "hu": "A csendes részeket és a várakozást kivágtam, a jó pillanatok maradtak.",
    "pl": "Cisza i czekanie są wycięte, dobre momenty zostały.",
    "ru": "Тишина и ожидание вырезаны, хорошие моменты остались.",
    "ar": "أزلت الأجزاء الهادئة والانتظار وبقيت اللحظات الجميلة.",
    "zh": "安静的部分和等待都剪掉了，好看的时刻都在。", "ja": "静かな部分と待ち時間はカットして、いい場面を残しました。",
}


def _values(f, lang: str) -> dict[str, str]:
    """What the slots of a line may be filled with: only what is known."""
    v = {k: f.values[k] for k in ("c", "k", "d") if f.values.get(k)}
    best = next((i for i, x in ((2, "penta"), (1, "quadra"), (0, "triple")) if x in f), None)
    if best is not None:
        v["m"] = MULTI.get(lang, MULTI[""])[best]
    stolen = next((i for i, x in ((0, "baron_steal"), (1, "dragon_steal")) if x in f), None)
    if stolen is not None:
        v["s"] = (STOLEN.get(lang) or STOLEN["en"])[stolen]
    return v


def _fill(line: str, v: dict[str, str]) -> str | None:
    import string

    need = {x[1] for x in string.Formatter().parse(line) if x[1]}
    if not need <= set(v):
        return None
    out = line.format(**v)
    return out[:1].upper() + out[1:]


def candidates(f, lang: str) -> list[tuple[str, str, int]]:
    """[(situation, title, which of its lines)] that the match proves, the strongest situation first."""
    v, out, seen = _values(f, lang), [], set()
    for key, needs in ORDER:
        if key in seen or not needs <= f.tokens:
            continue
        if key in LOOSE and seen and (f.tokens & {"win", "loss"} or key == "match" and len(out) >= 4):
            continue  # (a result says more)
        if key == "feed_loss" and f.tokens & {"kills_many", "triple", "quadra", "penta"}:
            continue  # ("Nothing worked today" beside 13 kills)
        seen.add(key)
        out += [(key, t, i) for i, ln in enumerate((LINES.get(lang) or LINES["en"])[key]) if (t := _fill(ln, v))]
    return out


def quoted(f, lang: str, said: str) -> str | None:
    """A line really said, and how the match went."""
    win, loss, plain = (LINES.get(lang) or LINES["en"])["quote"]
    return _fill(win if "win" in f else loss if "loss" in f else plain, {**_values(f, lang), "q": said})


# what a title may only say when it is proven (the free titles of the local model, used when nothing is known)
CLAIMS = {
    "win": r"\b(?:won|wins?|winning|victory|kazan\w*|galibiyet\w*|ganamos|gan[éo]|victoria|ganhamos|ganhei|vit[óo]ria|gewinn\w*|"
           r"gewonnen|sieg\w*|gagn\w*|victoire|nyer\w*|megnyer\w*|győz\w*|wygr\w*|выигр\w*|побед\w*)|فوز|فزنا|فزت|[赢贏]|胜利|勝|comeback|turned it around",
    "loss": r"\b(?:lost|lose|losing|defeat\w*|kaybe[dt]\w*|mağlubiyet\w*|perdimos|perd[íi]|derrota|perdemos|verl[oi]\w*|niederlage|"
            r"perd(?:u|s|ons)?|défaite|kikapt\w*|vesz[ít]\w*|elveszít\w*|przegr\w*|проигр\w*|поражени\w*)\b|خسر|هزيمة|[输輸]|負け",
    "multi": r"penta|quadra|triple|\bace\b|пента|квадра|трипл|эйс|بنتا|كوادرا|تريبل|آيس|[三四五]杀|团灭|トリプル|クアドラ|ペンタ|エース",
    "steal": r"\b(?:st[eo]l\w*|çal(?:dı|ıp)\w*|rob(?:amos|é|ei)|geklaut|vol[ée]\w*|ellop\w*|ukrad\w*|украл\w*)\b|سرق|抢|横取り",
}


def unproven(text: str, lang: str, f, gid: str | None = None) -> bool:
    """Does it tell a result, a multikill, a steal or your death that nothing proves, or name a champion that isn't yours
    ("Kassadin ile harika bir savaş" in a Yorick match)?"""
    import re

    from . import bankfacts, deathproof

    mine = (f.values.get("c") or "").casefold()
    if gid and any(n.casefold() != mine for n in bankfacts.champions_in(text or "", gid)):
        return True
    have = {"multi": {"triple", "quadra", "penta", "ace"}}
    return any(re.search(rx, text or "", re.I) and not have.get(k, {k}) & f.tokens for k, rx in CLAIMS.items()) \
        or "death" not in f and deathproof.claims(text or "", lang)


PICK = {"type": "object", "required": ["best"], "properties": {
    "best": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"type": "integer"}}}}


def ask(model, f, lang: str, what: str) -> list[str]:
    """The titles the local model finds best for this match ([] = no answer: the code picks alone). It never writes one."""
    rows = [t for _s, t, _i in candidates(f, lang)][:12]
    if model is None or len(rows) < 3:
        return []
    try:
        got = model.json("You choose titles for a gamer's videos. Answer only with JSON that matches the schema.",
                         f"A whole match as one long video: {what[:300]}\n\nFinished titles, all of them true:\n"
                         + "\n".join(f"{i}. {t}" for i, t in enumerate(rows, 1))
                         + "\n\nWhich 3 tell this match best (its biggest moment and how it ended) and make a viewer curious? "
                           "Answer with their numbers, the best first.", PICK, temperature=0.1, num_predict=60)
        return [rows[int(i) - 1] for i in dict.fromkeys(got.get("best") or []) if 1 <= int(i) <= len(rows)][:3]
    except Exception:  # noqa: BLE001 - the pick is a bonus
        return []


def titles(f, lang: str, *, n: int = 4, key: str = "", seen=(), shorts=(), said=(), picks=(), ok=None) -> list[str]:
    """Up to n different titles, every one proven. seen: shown for this video before; shorts: the match's own Shorts (no
    title of theirs comes again); said: clearly heard lines; picks: titles the model likes; ok(title) = the quality gate.
    What the last long videos used comes again only when nothing else is left."""
    from . import bankpick, options

    recent = set(bankpick.memory()["recent"]["longplain"])

    gone = {options.key(t) for t in seen}
    other = {options.key(t) for t in shorts}
    pool = [(s, t, i) for s, t, i in candidates(f, lang) if options.key(t) not in other and (ok is None or ok(t))]
    fresh = [x for x in pool if options.key(x[1]) not in gone | recent]
    pool = fresh + [x for x in pool if x not in fresh]
    out: list[tuple[str, str, int]] = []
    c = (f.values.get("c") or "").casefold()

    event = any(x[0] != "match" for x in pool)  # something happened: "I played a match" never comes first, whatever the model likes
    # (a plain win or loss line without a name is kept for the matches whose champion nobody knows: they have no other)
    def points(x: tuple[str, str, int], at: int) -> float:
        s, t, i = x
        return -at * 0.5 - 6 * sum(o[0] == s for o in out) - 3 * sum(o[2] == i for o in out) + 4 * (t in picks) \
            - 3 * (not out and f"{lang}:{s}:{i}" in recent) + (3 if not out and c and c in t.casefold() else 0) - 30 * (x not in fresh) - 4 * (not out and "?" in t + "？؟") \
            - 5 * (bool(c) and s in ("win", "loss") and c not in t.casefold()) \
            - 12 * (not out and s == "match" and event) \
            + int(hashlib.sha1(f"{key}:{t}".encode()).hexdigest()[:4], 16) % 100 / 60

    quote = next((t for q in said if (t := quoted(f, lang, q)) and options.key(t) not in gone | other
                  and not any(options.key(q) in options.key(s) for s in shorts) and (ok is None or ok(t))), None)
    while pool and len(out) < n - bool(quote):
        if len(out) + bool(quote) >= 2 and not any(x in fresh for x in pool):
            break  # two to choose from: nothing that this or the last videos already had
        best = max(enumerate(pool), key=lambda x: points(x[1], x[0]))[1]
        out.append(best)
        pool = [x for x in pool if x != best]
    texts = [t for _s, t, _i in out]
    if quote:
        texts.insert(min(2, len(texts)), quote)
    bankpick._remember("longplain", [*(f"{lang}:{s}:{i}" for s, _t, i in out[:1]), *(options.key(t) for t in texts)])
    return texts[:n]


def body(f, lang: str, title: str, used=(), *, cut: bool = True) -> str:
    """The description: first a sentence like the title (the same situation, another line), then the numbers, then the cut."""
    from . import options

    rows = candidates(f, lang)
    if not rows:
        return ""
    here = next((s for s, t, _i in rows if t == title), next((s for s, _t, _i in rows if title.startswith(('"', "「"))), rows[0][0]))
    taken = {options.key(t) for t in (title, *used)}
    first = next((t for want in (here, None) for s, t, _i in rows if (want is None or s == want) and options.key(t) not in taken
                  and not t.endswith(("?", "？", "؟"))), None) or next((t for _s, t, _i in rows if t != title and not t.endswith(("?", "？", "؟"))), rows[0][1])
    end = "。" if lang in ("zh", "ja") else "."
    parts = [] if first == title else [first + ("" if first.endswith(("?", "？", "؟", "!", ".")) else end)]  # (never the title again)
    v = f.values
    if "scored" in f and v.get("c") and all(v.get(k) not in (None, "") for k in ("k", "d", "as")):
        names = SCORE_SHORT if v["c"].casefold() in f"{title} {first}".casefold() else SCORE
        parts.append((names.get(lang) or names["en"]).format(c=v["c"], k=v["k"], d=v["d"], a=v["as"]))
    if cut:
        parts.append(CUT.get(lang) or CUT["en"])
    return ("" if lang in ("zh", "ja") else " ").join(parts)
