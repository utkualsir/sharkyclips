"""The opening of https://sharkyclips.com/ (1.2.137): the water line opens, the fin rises out of the water, a light
passes over it, the letters take their places, then the logo and the name fly to where they stand in the header.

Only the home pages of the new address have it (build.py: SITE == "web"), once per visit. The page is complete in the
HTML from the start and the same for everybody, a search engine too: this only lies on top of it for 1.6 seconds.
  * a small script in <head> decides before the first paint (class "intro" on <html>). No JavaScript, an address with
    "#...", "reduce motion", a tab in the background, no session storage: the class never comes, nothing shows
  * everything moves by transform and opacity; the letters are shapes, so no font can change under them
  * a click, a key, the wheel or a touch ends it at once; whatever happens to the script, the stylesheet alone takes
    it away after 2.4 seconds
The letters: "SharkyClips" in Archivo (weight 800, width 125 %, letter-spacing -0.01em) as the header writes it, 1000
units to the em: (letter, where it starts, its width, its shape). Checked by frontend/scripts/intro-check.mjs.
"""
from __future__ import annotations

import re

WIDTH, HEIGHT = 7234, 1088
LETTERS = [
    ('S', 0, 857,
     "M452 890Q368 890 295 880Q222 870 167 845Q112 820 81 775Q50 730 50 661Q50 659 50 656Q50 653 51 650H251Q250 654 250 658Q249 662 249 667Q249 698 272 715Q296 733 338 740Q380 747 437 747Q460 747 485 746Q509 744 532 741Q555 737 573 730Q592 723 603 713Q613 702 613 686Q613 665 591 652Q568 640 528 632Q489 625 441 619Q392 613 340 605Q288 596 239 582Q190 567 151 543Q112 519 89 481Q66 443 66 389Q66 334 94 295Q121 255 171 229Q221 203 289 191Q357 178 437 178Q519 178 585 191Q652 204 699 229Q747 255 773 293Q798 332 798 384V398H601V390Q601 369 583 353Q565 336 530 327Q496 317 447 317Q388 317 350 324Q312 332 294 345Q276 357 276 373Q276 393 299 405Q322 416 361 423Q400 430 449 436Q497 442 549 450Q602 458 650 472Q699 486 738 510Q777 533 800 570Q823 606 823 659Q823 742 775 793Q727 844 643 867Q560 890 452 890Z"),
    ('h', 857, 745,
     "M65 878V153H250V417H257Q285 388 318 371Q351 353 388 346Q425 338 462 338Q539 338 590 363Q641 387 667 436Q692 486 692 560V878H508V585Q508 558 500 538Q493 517 478 503Q464 490 442 483Q421 476 393 476Q354 476 321 492Q289 508 269 537Q250 565 250 603V878Z"),
    ('a', 1602, 766,
     "M270 890Q221 890 178 883Q136 876 104 858Q73 841 55 810Q38 780 38 733Q38 670 72 634Q106 597 169 581Q232 564 317 559Q403 555 506 555V539Q506 508 491 490Q475 472 446 464Q416 456 372 456Q340 456 310 461Q280 466 261 476Q242 487 242 505V513H55Q54 509 54 506Q54 503 54 498Q54 451 91 415Q128 379 201 359Q274 338 381 338Q481 338 550 356Q619 373 655 411Q690 450 690 515V726Q690 743 698 754Q706 765 723 765H776V871Q762 877 731 884Q700 890 665 890Q616 890 586 880Q556 870 542 852Q527 835 521 814H513Q485 837 447 855Q410 872 366 881Q322 890 270 890ZM322 773Q345 773 375 768Q406 762 436 751Q466 740 486 723Q506 705 506 680V650Q407 650 344 658Q281 666 251 682Q221 699 221 725Q221 745 236 756Q250 766 274 769Q297 773 322 773Z"),
    ('r', 2368, 470,
     "M65 878V350H215L227 440H236Q251 408 275 385Q300 362 331 350Q362 338 397 338Q417 338 436 341Q454 343 470 350V495H382Q347 495 322 506Q297 518 281 537Q265 557 257 581Q250 606 250 634V878Z"),
    ('k', 2838, 703,
     "M65 878V153H250V566L490 350H717L495 561L724 878H506L355 663L250 739V878Z"),
    ('y', 3541, 696,
     "M155 1083Q121 1083 94 1077Q68 1072 46 1065V957H129Q170 957 195 947Q219 937 233 919Q247 901 259 878L2 350H204L305 594Q312 610 321 634Q331 658 340 682Q350 707 357 725H366Q369 718 374 702Q380 686 387 666Q395 646 403 626Q410 606 416 591L510 350H703L480 831Q454 885 427 931Q401 977 365 1011Q329 1045 278 1064Q227 1083 155 1083Z"),
    ('C', 4237, 932,
     "M487 890Q343 890 247 850Q151 809 103 730Q55 651 55 534Q55 363 166 271Q276 178 488 178Q606 178 696 214Q786 249 837 314Q887 378 887 466H689Q689 423 663 393Q638 362 592 346Q546 329 485 329Q413 329 364 354Q315 378 290 421Q264 464 264 521V546Q264 603 290 646Q315 690 363 714Q412 739 482 739Q548 739 596 723Q643 708 669 678Q694 648 694 606H888Q888 691 839 755Q790 819 701 855Q611 890 487 890Z"),
    ('l', 5169, 305,
     "M65 878V153H250V878Z"),
    ('i', 5474, 305,
     "M65 277V153H250V277ZM65 878V350H250V878Z"),
    ('p', 5779, 755,
     "M65 1070V350H215L230 433H238Q278 380 331 359Q385 338 445 338Q526 338 588 368Q651 398 687 459Q722 520 722 614Q722 708 687 769Q651 831 590 860Q528 890 450 890Q415 890 379 882Q343 875 312 858Q280 842 258 816H250V1070ZM393 752Q440 752 471 736Q503 719 519 690Q535 660 535 623V606Q535 567 519 538Q503 508 471 492Q439 476 392 476Q345 476 313 493Q281 510 265 540Q249 570 249 611V617Q249 647 258 672Q267 697 285 715Q303 732 330 742Q357 752 393 752Z"),
    ('s', 6534, 700,
     "M353 890Q294 890 238 880Q181 871 136 852Q90 832 63 801Q36 770 36 727Q36 723 37 719Q37 715 38 711H228Q227 714 227 717Q227 719 227 721Q227 742 245 755Q263 768 291 774Q320 780 354 780Q382 780 414 777Q445 773 467 763Q488 753 488 732Q488 709 460 700Q431 691 384 686Q336 680 276 672Q231 666 191 655Q151 645 120 627Q89 608 71 580Q54 551 54 510Q54 462 77 429Q101 396 143 376Q185 356 241 347Q297 338 362 338Q419 338 471 347Q524 356 565 374Q607 393 631 421Q655 450 655 489Q655 493 655 497Q655 501 654 504H465V497Q465 480 450 470Q434 459 410 454Q387 449 360 449Q349 449 329 450Q309 450 288 454Q267 458 252 466Q238 474 238 489Q238 508 262 516Q287 525 327 529Q368 533 415 539Q463 544 509 553Q556 562 592 579Q629 597 651 628Q672 659 672 708Q672 760 649 795Q625 830 582 851Q539 872 480 881Q422 890 353 890Z"),
]

FIN = "M13 44C17.5 33 28 18 48.5 11.5C42 20 39.5 32 46.5 44ZM25.5 30L25.5 40.5L35 35.25Z"
WAVE = "M8 50Q11 48.4 14 50Q17 51.6 20 50Q23 48.4 26 50Q29 51.6 32 50Q35 48.4 38 50Q41 51.6 44 50Q47 48.4 50 50Q53 51.6 56 50"
IN_LOGO = 'transform="translate(5.744 5.744) scale(.8205)"'  # the fin and the wave inside img/logo-*.svg (64 x 64)

# decided before anything is painted; the flag is set at once: a reload in the middle doesn't play it again
HEAD = """<script>try{if(!location.hash&&!document.hidden&&!matchMedia("(prefers-reduced-motion:reduce)").matches&&!sessionStorage.getItem("sc-intro")){sessionStorage.setItem("sc-intro","1");document.documentElement.classList.add("intro")}}catch(e){}</script>"""

_CSS = """
.intro-box { display: none; }
.intro .intro-box { display: block; position: fixed; inset: 0; z-index: 50; overflow: hidden; direction: ltr; cursor: default;
  --fin: #fff; --water: #5b9bff; --tile: #0e1a33; --edge: #2b3e66; --s: clamp(128px, 24vmin, 208px);
  animation: in-gone 2.4s linear forwards; }
@media (prefers-color-scheme: light) { .intro:not([data-theme="dark"]) .intro-box { --fin: #1650c8; --water: #1f6fe5; --tile: #fff; --edge: #d5e1f5; } }
.intro[data-theme="light"] .intro-box { --fin: #1650c8; --water: #1f6fe5; --tile: #fff; --edge: #d5e1f5; }
.intro-box * { position: absolute; }
.intro-box svg { display: block; width: 100%; height: 100%; overflow: visible; }
.intro-box svg * { position: static; }
.in-bg { inset: 0; background: var(--bg); }
.in-glow { left: 50%; top: 46%; width: 150vmax; height: 90vmax; margin: -45vmax 0 0 -75vmax; opacity: 0;
  background: radial-gradient(closest-side, color-mix(in srgb, var(--water) 20%, transparent), transparent); animation: in-show .7s ease-out forwards; }
.in-line { left: 0; right: 0; top: calc(46% + var(--s) * .154); height: 2px; transform: scaleX(0);
  background: linear-gradient(90deg, transparent, var(--water) 30%, var(--fin) 50%, var(--water) 70%, transparent); animation: in-open .62s cubic-bezier(.3,.6,.1,1) forwards, in-hide .5s .62s ease-in-out forwards; }
.in-ring { left: 50%; top: calc(46% + var(--s) * .154); width: calc(var(--s) * 2.4); height: calc(var(--s) * .34); margin: calc(var(--s) * -.17 + 1px) 0 0 calc(var(--s) * -1.2);
  border: 1.5px solid var(--water); border-radius: 50%; opacity: 0; transform: scale(.16); animation: in-ring .85s .2s cubic-bezier(.2,.6,.3,1) forwards; }
.in-ring + .in-ring { animation-delay: .4s; }
.in-mark { left: 50%; top: 46%; width: var(--s); height: var(--s); margin: calc(var(--s) * -.5) 0 0 calc(var(--s) * -.5); transform-origin: 0 0; }
.in-mark > * { inset: 0; }
.in-tile { opacity: 0; }
.in-sea { bottom: 34.2%; overflow: hidden; }
.in-mark .in-fin { left: 0; top: 0; width: var(--s); height: var(--s); transform: translate(-7%, 62%) rotate(-7deg); transform-origin: 46% 66%; animation: in-rise .72s .16s cubic-bezier(.16,.8,.24,1) forwards; }
.in-back { top: 65.8%; bottom: auto; height: 26%; overflow: hidden; opacity: .16;
  -webkit-mask: linear-gradient(#000, transparent); mask: linear-gradient(#000, transparent); }
.in-mark .in-back .in-fin { top: calc(var(--s) * -.658); transform: translate(-7%, -62%) scaleY(-1) rotate(-7deg); animation-name: in-rise-back; }
.in-wave { opacity: 0; transform: scaleX(.3); animation: in-wave .5s .42s cubic-bezier(.2,.7,.2,1) forwards; }
.in-light { overflow: hidden; -webkit-mask: @MASK@ 0 0/100% 100%; mask: @MASK@ 0 0/100% 100%; }
.in-light i { inset: -10% auto -10% 0; width: 46%; opacity: 0; transform: translateX(-130%) skewX(-18deg);
  background: linear-gradient(90deg, transparent, #9ec2ff, transparent); animation: in-light .46s .62s cubic-bezier(.4,.1,.5,1) forwards; }
.in-word { left: 50%; top: calc(46% + var(--s) * .56); width: calc(var(--s) * 2.3); aspect-ratio: @W@/@H@; margin-left: calc(var(--s) * -1.15); transform-origin: 0 0; }
.in-word svg { top: 0; height: 100%; fill: var(--strong); opacity: 0; transform: translate(var(--x), 46%); animation: in-letter .42s cubic-bezier(.16,.8,.24,1) forwards; }
.in-clock { animation: in-show .94s linear forwards; }
.intro .brand { animation: in-hold 2.4s step-end; }
@keyframes in-show { to { opacity: 1; } }
@keyframes in-hide { to { opacity: 0; } }
@keyframes in-open { to { transform: none; } }
@keyframes in-ring { 0% { opacity: 0; } 22% { opacity: .5; } 100% { opacity: 0; transform: none; } }
@keyframes in-rise { to { transform: none; } }
@keyframes in-rise-back { to { transform: scaleY(-1); } }
@keyframes in-wave { to { opacity: 1; transform: none; } }
@keyframes in-light { 25%, 70% { opacity: .85; } 100% { opacity: 0; transform: translateX(240%) skewX(-18deg); } }
@keyframes in-letter { 60% { opacity: 1; } 100% { opacity: 1; transform: none; } }
@keyframes in-hold { from { opacity: 0; } to { opacity: 1; } }
@keyframes in-gone { 0%, 88% { opacity: 1; visibility: visible; } 100% { opacity: 0; visibility: hidden; } }
@media print { .intro .intro-box { display: none; } }
"""

# "go" = the flight (after the last letter), "off" = away, at once when somebody wants to use the page
JS = """<script>(function(){var d=document.documentElement,o=document.getElementById("intro");if(!o||!d.classList.contains("intro"))return;
var g=0,E=["pointerdown","keydown","wheel","touchstart","scroll"],q=function(s){return o.querySelector(s)};
function no(e){e.preventDefault();e.stopPropagation();removeEventListener("click",no,true)}
function end(){E.forEach(function(n){removeEventListener(n,skip,true)});d.classList.remove("intro");o.remove()}
function fade(e,ms,w,k){return e.animate({opacity:[getComputedStyle(e).opacity,0]},{duration:ms,delay:w||0,easing:k||"ease-out",fill:"forwards"})}
function skip(e){if(g===2)return;var p=e&&/^(p|t)/.test(e.type)&&g===0;if(p){addEventListener("click",no,true);setTimeout(function(){removeEventListener("click",no,true)},700)}g=2;o.style.pointerEvents="none";var b=document.querySelector(".brand");b.style.animation="none";b.getAnimations().forEach(function(a){a.cancel()});fade(o,150).onfinish=end}
function fly(){if(g)return;if(getComputedStyle(o).visibility==="hidden")return end();g=1;try{
var b=document.querySelector(".brand"),i=[].filter.call(b.querySelectorAll("img"),function(x){return x.offsetWidth})[0],r=document.createRange(),t=b.lastChild;
r.selectNodeContents(t);var m=q(".in-mark"),w=q(".in-word"),I=i.getBoundingClientRect(),T=r.getBoundingClientRect(),c={duration:480,fill:"forwards"};
if(I.bottom<0||!T.width)return skip();
[[m,I,"cubic-bezier(.42,.02,.1,1)"],[w,T,"cubic-bezier(.56,.04,.12,1)"]].forEach(function(p){c.easing=p[2];var a=p[0].getBoundingClientRect(),z=p[1];p[0].animate({transform:["none","translate("+(z.left-a.left)+"px,"+(z.top-a.top)+"px) scale("+z.width/a.width+","+z.height/a.height+")"]},c)});
q(".in-tile").animate({opacity:[0,1]},{duration:300,delay:140,fill:"forwards"});
fade(q(".in-back"),160);fade(q(".in-glow"),300);fade(q(".in-bg"),380,70,"ease-in-out");
var h=document.querySelector(".hero");h&&h.animate({transform:["translateY(14px)","none"]},{duration:470,delay:30,easing:"cubic-bezier(.2,.7,.2,1)",fill:"backwards"});
b.style.animation="none";b.animate({opacity:[0,0,1,1],offset:[0,.9,.9,1]},500).onfinish=function(){g<2&&end()};
o.style.pointerEvents="none";[m,w].forEach(function(x){fade(x,50,450,"linear")})}catch(e){end()}}
E.forEach(function(n){addEventListener(n,skip,{capture:true,passive:true})});
q(".in-clock").addEventListener("animationend",fly)})()</script>"""


def css() -> str:
    mask = "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Cpath fill-rule='evenodd' " \
           f"{IN_LOGO.replace(chr(34), chr(39))} d='{FIN}'/%3E%3C/svg%3E\")"
    s = re.sub(r"\s+", " ", _CSS)
    s = re.sub(r"\s*([{};,>])\s*", r"\1", s).replace(";}", "}").strip()
    return "<style>" + s.replace("@MASK@", mask).replace("@W@", str(WIDTH)).replace("@H@", str(HEIGHT)) + "</style>"


def markup() -> str:
    """Lies on the page right after <body>; nothing in it is read out or can be reached with the keyboard."""
    fin = f'<svg class="in-fin" viewBox="0 0 64 64"><path {IN_LOGO} fill="var(--fin)" fill-rule="evenodd" d="{FIN}"/></svg>'
    n = len(LETTERS)
    word = "".join(
        f'<svg viewBox="0 0 {w} {HEIGHT}" style="left:{x / WIDTH:.3%};width:{w / WIDTH:.3%};--x:{(i - (n - 1) / 2) * 5:.0f}%;animation-delay:{410 + 14 * i}ms">'
        f'<path d="{d}"/></svg>' for i, (_, x, w, d) in enumerate(LETTERS))
    return ('<div class="intro-box" id="intro" aria-hidden="true"><div class="in-bg"></div><div class="in-glow"></div><div class="in-line"></div>'
            '<div class="in-ring"></div><div class="in-ring"></div>'
            '<div class="in-mark"><div class="in-tile"><svg viewBox="0 0 64 64"><rect x=".8" y=".8" width="62.4" height="62.4" rx="16.2" fill="var(--tile)" stroke="var(--edge)" stroke-width="1.6"/></svg></div>'
            f'<div class="in-back">{fin}</div><div class="in-sea">{fin}</div>'
            f'<div class="in-wave"><svg viewBox="0 0 64 64"><path {IN_LOGO} d="{WAVE}" fill="none" stroke="var(--water)" stroke-width="3.4" stroke-linecap="round"/></svg></div>'
            '<div class="in-light"><i></i></div></div>'
            f'<div class="in-word">{word}</div><i class="in-clock"></i></div>')
