# Literatür taraması (Assg4 + 18 Kasım makalesi)

Amaç survey değil; üç soruya kaynaklı cevap:
(1) Abalone'da hangi arama kullanılmış? (2) Hangi değerlendirme feature'ları? (3) Oyunlarda öğrenme nasıl kullanılmış?
Her kaynağın altında: ne yapmışlar / ne bulmuşlar / bize ne katıyor. Künyeler IEEE formatında, makaleye doğrudan taşınabilir.
**Kural:** sunumda ya da makalede atıf yapmadan önce kaynağın ilgili bölümünü kendiniz okuyun.

---

## A. Abalone'a özgü çalışmalar

**[1] N. P. P. M. Lemmens, "Constructing an Abalone game-playing agent," B.Sc. paper, Maastricht Univ., 2005.**
Okundu (tam metin). Abalone'un karmaşıklığını hesaplıyor: state-space ≈ 6,5×10²³, ortalama dallanma ≈ 60, ortalama oyun 87 ply → game-tree ≈ 5×10¹⁵⁴.
Ajan: alpha-beta + move ordering (önce itmeler, büyük gruplar önce) + transposition table. Değerlendirme fonksiyonu
`eval = Σ wᵢ fᵢ − w₆ f₆`: f₁ merkeze (E5) Manhattan uzaklık farkı, f₂ cohesion (komşu takım arkadaşı sayısı farkı),
f₃ rakibin güçlü grubunu bölme, f₄ temas halinde grubu güçlendirme, f₅/f₆ rakip ve kendi kaybedilen taşlar.
Ağırlıklar deneme-yanılmayla bulunmuş; merkez ve cohesion durumuna göre 9 farklı "mod".
Ajan **yalnızca derinlik 2**'de aranıyor (hamle üretimi yavaş olduğu için); buna rağmen üçüncü parti programlara kaybetmemiş, çoğu oyun döngüyle beraberlik.
"Future research" listesi: iterative deepening, killer/history heuristic, ağırlıkların makine öğrenmesiyle ayarlanması, açılış kitabı.
**Bize katkısı:** Feature setimizin temeli (f₁, f₂, f₅/f₆; f₃/f₄ eklenebilir). Assg3 ajanımız da derinlik 2'deydi:
final ajan, Lemmens'in "future research" listesini (ID, killer, öğrenilmiş ağırlıklar) uygulayan bir sonraki adım olarak anlatılabilir.
Beraberlik/döngü gözlemi → D4 (repetition kuralı).

**[2] P. Chorus, "Implementing a computer player for Abalone using alpha-beta and Monte-Carlo search," M.Sc. thesis (DKE 09-13), Maastricht Univ., 2009.**
Alpha-beta'yı move ordering, killer moves, transposition table ve quiescence search ile güçlendiriyor; Monte-Carlo aramayı derinlik-sınırlı simülasyonlarla.
Sonuç: Abalone için **alpha-beta, Monte-Carlo aramadan çok daha iyi**. ABA-PRO'ya karşı da oyunlar oynatılmış.
**Bize katkısı:** Final arama yığınımızın (αβ + ordering + killer + TT + quiescence) birebir literatür karşılığı; "neden MCTS değil" sorusunun ilk kaynağı.

**[3] A. Papadopoulos, K. Toumpas, A. Chrysopoulos, and P. A. Mitkas, "Exploring optimization strategies in board game Abalone for Alpha-Beta search," in Proc. IEEE Conf. Computational Intelligence and Games (CIG), 2012.**
Abalone için verimli bir minimax/αβ tasarımı; αβ verimliliğini artıran teknikleri inceliyor, αβ'ye olasılıksal öğeler ekleyen yeni teknikler öneriyor.
Görece düşük dallanmalı ve iyi değerlendirme fonksiyonlu mükemmel bilgili oyunlarda αβ'nin MCTS'den verimli olduğunu belirtiyor.
**Bize katkısı:** IEEE yayını → makalede birincil kaynak. Ablation deneyimizin (hangi iyileştirme ne kazandırıyor) karşılaştırma noktası.

**[4] M. Hauff, "Systematischer Vergleich von Alpha-Beta und Monte-Carlo Tree Search für das Spiel Abalone," B.Sc. thesis, TU Berlin, 2024.**
İki algoritmanın geliştirilmiş varyantlarını Abalone'da sistematik karşılaştırıyor: **alpha-beta açıkça üstün**.
**Bize katkısı:** En güncel kaynak; "αβ > MCTS (Abalone'da)" sonucunu 2009 ve 2012'den sonra tekrar doğruluyor. (Almanca; özet ve sonuç bölümü yeterli.)

**[5] E. Özcan and B. Hulagu, "A simple intelligent agent for playing Abalone game: ABLA," in Proc. 13th Turkish Symp. Artificial Intelligence and Neural Networks (TAINN), 2004, pp. 281–290.**
Basit bir Abalone ajanı ve heuristiği; Lemmens merkez + cohesion heuristiklerinin iyi çalıştığını bu çalışmaya dayandırıyor.
**Bize katkısı:** Merkez ve cohesion feature'larının kaynağı. Türk yazarlı, Türkiye'de yapılmış bir sempozyum bildirisi.

**[6] O. Aichholzer, F. Aurenhammer, and T. Werner, "Algorithmic fun – Abalone," Telematik, vol. 1 (Special Issue on Foundations of Information Processing), pp. 4–6, 2002.**
En güçlü bilinen Abalone programı **Aba-Pro**'nun arkasındaki fikirler; Aba-Pro 2003 ICGA (Graz) turnuvasını kazanmış.
**Bize katkısı:** "En iyi programlar ne yapıyor" referansı. Kısa makale; tamamını okuyun.

**[7] T. Claußen, "Mastering the game of Abalone using deep reinforcement learning and self-play," B.Sc. thesis, Hochschule Hannover, 2022.**
AlphaGo/AlphaZero yaklaşımını Abalone'a uygulamış; **hesaplama kaynakları yetmediği için** o başarıyı tekrar üretememiş.
**Bize katkısı:** Ch22/Ch23 bölümünün anahtarı: derin RL Abalone'da denenmiş, ve neden bizim kapsamımızda olmadığı kaynaklı olarak gösterilebilir.

---

## B. Arama teknikleri (Ch3, Ch6)

**[8] S. Russell and P. Norvig, *Artificial Intelligence: A Modern Approach*, 4th Global ed. Pearson.** (Yılı elinizdeki baskıdan yazın.)
Kavramların ders kaynağı: Ch2 rasyonel ajan, Ch3 formülasyon/IDS, Ch4 AND–OR/local search, Ch6 αβ/evaluation/MCTS, Ch19/22/23.

**[9] D. E. Knuth and R. W. Moore, "An analysis of alpha-beta pruning," *Artificial Intelligence*, vol. 6, no. 4, pp. 293–326, 1975.**
αβ'nin en iyi sıralamada yaklaşık b^(d/2) düğüm açtığının klasik analizi → E2 deneyindeki teorik referans.

**[10] A. L. Zobrist, "A new hashing method with application for game playing," Tech. Rep. 88, Univ. of Wisconsin, 1970.**
Pozisyon hash'i → transposition table ve repetition kuralı.

**[11] S. G. Akl and M. M. Newborn, "The principal continuation and the killer heuristic," in Proc. ACM Annual Conf., 1977, pp. 466–473.** → killer moves.

**[12] J. Schaeffer, "The history heuristic and alpha-beta search enhancements in practice," *IEEE Trans. Pattern Anal. Mach. Intell.*, vol. 11, no. 11, pp. 1203–1212, 1989.** → move ordering iyileştirmeleri (history heuristic, opsiyonel).

**[13] L. V. Allis, *Searching for Solutions in Games and Artificial Intelligence*, Ph.D. dissertation, Univ. of Limburg, Maastricht, 1994.** → state-space / game-tree karmaşıklık tanımları.

## C. Oyunlarda öğrenme (Ch19, Ch22, Ch23)

**[14] G. Tesauro, "Temporal difference learning and TD-Gammon," *Commun. ACM*, vol. 38, no. 3, pp. 58–68, 1995.**
Self-play + TD ile değerlendirme fonksiyonu öğrenmenin klasik örneği (Ch23 slaytındaki "hall of fame").

**[15] D. Silver et al., "Mastering the game of Go with deep neural networks and tree search," *Nature*, vol. 529, pp. 484–489, 2016.** → AlphaGo: derin policy/value ağları + MCTS.

**[16] D. Silver et al., "A general reinforcement learning algorithm that masters chess, shogi, and Go through self-play," *Science*, vol. 362, no. 6419, pp. 1140–1144, 2018.** (ön baskı: arXiv:1712.01815)
AlphaZero: yalnızca kurallar + self-play. Ön baskıya göre self-play oyunları 5.000 birinci nesil TPU ile üretilmiş → ölçek karşılaştırması: neden bizde derin RL yok.

---

## Literatürden çıkan tasarım kararları

| Karar | Dayanak |
|---|---|
| Ana arama αβ, MCTS değil | Chorus 2009 [2], Papadopoulos 2012 [3], Hauff 2024 [4]: Abalone'da αβ üstün |
| αβ iyileştirmeleri: ordering, killer, TT, quiescence, ID | Chorus [2]; Lemmens'in future work listesi [1]; Knuth & Moore [9], Zobrist [10], Akl & Newborn [11] |
| Feature'lar: merkez, cohesion, materyal (+ kenar tehdidi, grup bölme) | Lemmens [1], Özcan & Hulagu [5] |
| Ağırlıkları öğrenmek (elle değil) | Lemmens future work [1]; Ch19 (logistic regression), Ch23 (self-play sonuçları) ; TD-Gammon [14] |
| Derin RL yok, literatürle tartışılır | Claußen 2022 [7] (Abalone'da denenmiş, kaynak yetmemiş); AlphaZero ölçeği [16] |
| Repetition = beraberlik, ply sınırı | Lemmens [1]: bilgisayar oyunları uzun sürüyor, döngüyle beraberlik |

## Okuma sırası (toplam ~3-4 saat)
1. Lemmens [1] (tamamı, 9 sayfa) — 2. Chorus [2] (özet, αβ bölümü, karşılaştırma tablosu) — 3. Aichholzer [6] (3 sayfa) —
4. Papadopoulos [3] (özet + teknikler) — 5. Claußen [7] (özet + sonuç) — 6. Hauff [4] (Kurzfassung + Ergebnisse) — 7. Tesauro [14] (giriş).
Ayrıca: Assg4 önergesindeki "e.g., a video" bağlantısı.
