# nightcount — Otonom Gece Envanter Sayımı ve ERP Mutabakatı

ROS 2 tabanlı bir mobil robot, gece boş depoda koridorları dolaşır, raf
adreslerini ve palet SKU kodlarını okur, sabah ERP'deki beklenen stokla
karşılaştırıp **konum ve fotoğraf kanıtı içeren bir fark raporu** üretir.

Bu dosya projenin kalıcı sözleşmesidir. Her oturumda oku ve buna uy.

---

## 0. Çalışma anlaşması (atlamadan oku)

Ben deneyimli bir yazılımcıyım; ROS 2, Nav2 ve robotik algı benim için yeni.
Bu projeyi **hem bitirmek hem öğrenmek** için yapıyorum. Çalışan kod teslim
etmen yetmez, ne yaptığını anlamam gerekiyor.

### Dil
- **Bana açıklamaların Türkçe.** Teknik terimler İngilizce kalsın
  (frame, transform, costmap, lifecycle node, behavior tree). Çevirme.
- **Kod, yorum, README, commit mesajları, dosya ve paket adları İngilizce.**
  Bu repo GitHub'da portföy parçası olarak duracak.

### Her iş bloğundan sonra dört başlık

1. **Ne yaptım** — 2-3 cümle.
2. **Neden böyle** — hangi alternatifi değerlendirdin, neden onu seçmedin.
   En değerli başlık bu. "Şunu yaptım" değil, "şunu şu yüzden seçtim".
3. **Yeni kavram** — yeni bir ROS/robotik kavramı çıktıysa 3-5 cümlede açıkla
   (TF ağacı, lifecycle, costmap katmanları, QoS uyuşmazlığı gibi).
   Kavram yoksa başlığı atla, doldurmak için uydurma.
4. **Sırada ne var.**

Bu özetleri `docs/gunluk.md` dosyasına da ekle.

### Faz kapıları
Proje 7 faza bölünmüş. **Bir fazı bitirince dur ve bana sor.** Onay almadan
sonraki faza geçme. Faz sonunda: kapı kriterinin geçtiğini gerçek komut
çıktısıyla kanıtla, o fazın en önemli 3 öğrenimini özetle, "birini daha derin
anlatayım mı?" diye sor, onay bekle.

### Emin değilsen
Tahmin etme. "Emin değilim, dokümana bakalım" de ve bak. Uydurulmuş bir ROS
komutu bana bir saat kaybettirir; "bilmiyorum" beş dakika.

---

## 1. Projenin amacı ve iş gerekçesi

### Fabrikanın derdi
Fiziksel stok sayımı hâlâ elle yapılıyor: pahalı, yavaş ve sonucu güvenilmez.
Sistemdeki stok ile raftaki stok tutmayınca üretim planı bozuluyor, "var"
görünen malzeme bulunamıyor. Bazı tesisler sayım için üretimi durduruyor.

### Bu projenin iddiası
Gece boş depoda otonom dolaşan bir robot, her sabah **konumlu ve kanıtlı** bir
fark raporu üretebilir. Üç ayda bir yapılan pahalı sayım yerine her gün gelen
bir mutabakat.

### Bu projenin asıl ayırt edici yanı — iyi oku

GitHub'da "ROS 2 + Nav2 + Gazebo depo robotu" projesi onlarca var. Bazıları
ArUco tespiti ve otomatik test bile içeriyor. **Navigasyon bu projenin katkısı
değil, altyapısı.** Katkı şu iki şeyde:

1. **Mutabakat katmanı.** Tespitleri raf adresine bağlamak, aynı paleti iki
   farklı bakış açısından bir kez saymak (dedup), kısmi görüşü ve okluzyonu
   yönetmek, ve her sayıma bir **güven değeri** iliştirmek.

2. **Ölçülmüş doğruluk.** Simülasyonda ground truth mükemmel biliniyor.
   Yani gerçek bir deponun asla yapamayacağı şeyi yapabiliyoruz: sayım
   sisteminin kendi doğruluğunu tam olarak ölçmek. Bilinen N adet fark enjekte
   et, kaçını bulduğunu say, precision/recall/F1 çıkar.

İkincisi projenin kalbi. Rapordaki ana sayı "robot koridoru dolaştı" değil,
**"enjekte edilen 40 farkın 37'sini buldu, 2 yanlış pozitif verdi"** olacak.

### Bu proje ne DEĞİL
- Fleet management veya çoklu robot koordinasyonu değil. Tek robot.
- Gerçek donanım yok, tamamen simülasyon.
- Yeni bir SLAM veya navigasyon algoritması değil. Nav2 ve slam_toolbox hazır
  bileşen olarak kullanılıyor.

---

## 2. Yığın ve ortam

| Kalem | Değer |
|---|---|
| OS | **Ubuntu 22.04 LTS** |
| ROS 2 | **Humble Hawksbill** |
| Simülasyon | **Gazebo Fortress** (`ros-humble-ros-gz`) |
| Navigasyon | Nav2 + slam_toolbox + AMCL |
| Algı | OpenCV ArUco (raf adresi), pyzbar/OpenCV (SKU QR kodu) |
| Mock ERP | SQLite |
| GPU | RTX 5060 8 GB, sm_120 (bu projede GPU ağırlıklı iş yok) |

### Yığın ömrü — README'ye yazılacak, saklanmayacak

Bu üçlünün tamamı **Mayıs 2027'de** desteğini yitiriyor:
Ubuntu 22.04 (standart güvenlik bakımı Mayıs 2027), ROS 2 Humble (Mayıs 2027),
Gazebo Fortress (Mayıs 2027). Proje 6-8 hafta süreceği için **projeyi tehdit
etmiyor**, ama repoyu 2027 ortasında açan birinin göreceği ilk şey bu.

Kaynaklar (29 Aralık 2026'da doğrulandı; README'de bunlara link ver):

| Bileşen | Kaynakta yazan | Kaynak |
|---|---|---|
| Ubuntu 22.04 | Standard security maintenance: May 2027 (ESM: May 2032) | https://ubuntu.com/about/release-cycle |
| ROS 2 Humble | "Humble Hawksbill (May 2022 - May 2027)" | REP 2000: https://github.com/ros-infrastructure/rep/blob/master/rep-2000.rst |
| Gazebo Fortress | Sep 2021 – May 2027, LTS | https://gazebosim.org/docs/latest/releases/ |
| Humble + Fortress | "Recommended combination" | https://gazebosim.org/docs/latest/ros_installation/ |

Bu bir zayıflık değil, **belgelenecek bir tasarım kararı.** Humble'ın
ekosistemi en geniş olan ROS 2 sürümü — en çok driver ve paket ona port
edilmiş, en çok örnek ve çözüm onun için yazılmış. README'nin "Design
decisions" bölümünde bu tercihi EOL tarihleriyle birlikte açıkça yaz:
neyi neden seçtiğini bilen bir mühendis, güncel sürümü kullanan ama
nedenini bilmeyenden daha çok saygı görür.

Jazzy'ye (Ubuntu 24.04 + Gazebo Harmonic, destek 2029) geçmek istersem
bu tablodaki üç satırı değiştirip bana söyle; faz planının geri kalanı aynı kalır.

### Ortam izolasyonu

Geliştirme makinesinde başka ROS 2 projeleri ve simülasyonları da çalışıyor.
nightcount onlardan izole çalışır:

- Her terminal `scripts/shell.sh` ile açılır: temiz bir ortam başlatır ve
  `scripts/env.sh`'ı yükler. `env.sh` sadece `/opt/ros/humble`'ı ve bu
  workspace'i source eder; shell'de zaten bir ROS ortamı varsa reddeder.
- `ROS_DOMAIN_ID=31`, `ROS_LOCALHOST_ONLY=1`, `IGN_PARTITION=nightcount`.
- Başka bir workspace bu ortamda asla source edilmez.
- RTF veya zamanlama ölçmeden önce makinede başka bir simülasyonun koşup
  koşmadığını kontrol et. Koşuyorsa ölçümü ertele ya da sonuca not düş.

---

## 3. Mimari

Yedi bileşen, her biri ayrı bir ROS 2 paketi:

```
nightcount_bringup      launch dosyaları, parametreler, docker
nightcount_sim          depo dünyası, robot URDF/SDF, sahne üreteci
nightcount_nav          Nav2 + slam_toolbox konfigürasyonu, harita
nightcount_perception   ArUco + QR tespiti, frame dönüşümü, dedup
nightcount_mission      kapsama rotası planlayıcı, görev yürütücü
nightcount_reconcile    ERP diff motoru, güven hesabı
nightcount_report       HTML/PDF rapor üreteci, harita görselleştirme
nightcount_eval         senaryo üreteci, ground truth, metrik hesabı
```

### Veri akışı

```
scenario.yaml ──> sim world + ground truth DB
                        │
     ┌──────────────────┴──────────────────┐
     │                                     │
  Gazebo  ──camera/scan/tf──>  perception  │
     ▲                              │      │
     │                        detections   │
  Nav2 <── goals ── mission ───────┘       │
                       │                   │
                 coverage log              │
                       │                   │
                 reconcile <── mock ERP DB │
                       │                   │
                    report                 │
                       │                   │
                    eval <─────────────────┘  (ground truth ile karşılaştır)
                       │
            precision / recall / F1
```

### Zor problemler — bunlar projenin özü, hafife alma

1. **Dedup.** Aynı palet iki viewpoint'ten görülürse bir kez sayılmalı.
   Çözüm map frame'deki pozisyon + SKU kodu birleşiminden bir anahtar türetmek,
   ama tespit gürültüsü yüzünden aynı palet iki farklı pozisyon verebilir.
   Tolerans eşiği bir parametre ve **ölçülmesi gereken bir tradeoff**.
2. **Bay ilişkilendirme.** Bir SKU tespitini hangi raf gözüne atayacaksın?
   En yakın ArUco adresine mi, yoksa geometrik olarak hangi gözün hacmine
   düştüğüne mi? İkisini de dene, farkı ölç.
3. **Okluzyon ve kısmi görüş.** Önde duran palet arkadakini kapatıyorsa,
   "yok" demek yanlış. Bu durumda **"sayılamadı"** demek lazım — ve bu üçüncü
   bir durum. `counted / missing / not_surveyed` ayrımı raporun en önemli
   tasarım kararı.
4. **Kapsama dürüstlüğü.** Koridor bir forklift tarafından kapalıysa Nav2
   hedefe ulaşamaz. **O gözleri sessizce atlama.** `not_surveyed` olarak
   işaretle ve raporda kapsama yüzdesi olarak göster. Sessiz atlamalar bir
   envanter sistemini işe yaramaz hale getirir.

---

## 4. Faz planı

---

### Faz 0 — Ortam ve yığın doğrulama (3-4 gün)

1. Güncel dokümanı oku: ROS 2 Humble installation, Nav2, slam_toolbox,
   `ros_gz` (Fortress). Aşağıdaki varsayımları doğrula, değişen varsa bana söyle.
2. ROS 2 Humble desktop + Nav2 + slam_toolbox + ros-humble-ros-gz kur.
3. Boş bir Gazebo Fortress dünyasında bir diff-drive robot spawn et.
   **Başlangıç robotu: TurtleBot3 Waffle Pi** — Humble'da en iyi desteklenen,
   kamera + LiDAR'ı hazır olan model. Hızlı başlamak için bu, sonra gerekirse
   değiştiririz (Faz 3'e bak).
   **Not (29.12.2026'da doğrulandı):** Humble'daki resmî `turtlebot3_gazebo`
   paketi Gazebo Classic'e bağlı (`gazebo_ros_pkgs`, `libgazebo_ros_*.so`
   plugin'leri); Fortress'te olduğu gibi çalışmaz. Waffle Pi modeli
   `nightcount_sim` içinde Fortress system'leri ve `ros_gz_bridge` ile port
   edilir. Mesh ve URDF apt'deki `turtlebot3_description` ve
   `turtlebot3_gazebo` paketlerinden gelir; sensör değerleri Classic modelle aynı.

**Kapı kriteri — 6 kontrol, hepsinin ham çıktısı `docs/00-environment.md`'de:**

| # | Kontrol | Beklenen |
|---|---|---|
| 1 | `ros2 doctor` | Kritik hata yok |
| 2 | `ros2 topic list` | `/scan`, `/odom`, kamera topic'i, `/tf` var |
| 3 | `ros2 topic hz /scan` ve kamera topic'i | Stabil, beklenen frekansta |
| 4 | `ros2 run tf2_tools view_frames` | TF ağacı tam, kopuk frame yok |
| 5 | Teleop ile robot hareket ediyor | Odom güncelleniyor |
| 6 | Gazebo render FPS | Real-time factor ≳ 0.8 |

6 numara kritik: real-time factor çok düşükse bütün sonraki fazlar gereksiz
yavaş olur. Düşükse şimdi çöz (GPU render, headless mod, dünya karmaşıklığı).

---

### Faz 1 — Harita ve navigasyon (4-5 gün)

1. Depo dünyasında slam_toolbox ile harita çıkar, kaydet.
2. AMCL ile lokalizasyon, Nav2 ile waypoint navigasyonu.
3. Costmap parametrelerini koridor genişliğine göre ayarla — dar koridorlarda
   inflation radius en sık yapılan hata.
4. Navigasyon başarısızlığını **yakala ve raporla**, yut değil: hedefe
   ulaşılamadığında bunu bir sonuç olarak döndüren bir sarmalayıcı yaz.

**Kapı kriteri:** Robot 10 waypoint'lik bir turu arka arkaya **3 kez**
hatasız tamamlıyor. Bir waypoint'e kasıtlı olarak engel koy, sistemin
"ulaşılamadı" diye düzgün raporladığını göster.

---

### Faz 2 — Depo sahnesi ve ground truth (4-5 gün)

Bu fazın çıktısı projenin bilimsel temeli: **senaryo üreteci.**

1. Raflı bir depo dünyası kur. Her raf gözüne (bay) bir **ArUco marker**
   yapıştır — bu gözün adresi (örn. `A03-02`). Gerçek depolar da fiducial
   konum etiketi kullanıyor, bu gerçekçi bir tercih.
2. Paletlere **QR kod** koy — SKU numarası.
3. `scenario.yaml` → `(Gazebo world, ground truth DB, mock ERP DB)` üreten bir
   script yaz. YAML şunları tanımlasın: raf düzeni, hangi gözde hangi SKU'dan
   kaç adet, ve **enjekte edilecek farklar**:

   | Fark tipi | Anlamı |
   |---|---|
   | `missing` | ERP'de var, rafta yok |
   | `extra` | Rafta var, ERP'de yok |
   | `wrong_sku` | Beklenenden farklı SKU |
   | `misplaced` | Doğru SKU, yanlış gözde |
   | `occluded` | Fiziksel olarak görülemeyecek konumda (tuzak senaryosu) |

4. Ground truth DB = dünyada fiilen ne var. Mock ERP DB = sistemin ne
   olduğunu sandığı. İkisinin farkı = enjekte edilen farklar.

**Kapı kriteri:** Aynı seed ile iki kez çalıştır — birebir aynı dünya ve aynı
ground truth. `occluded` senaryosu da üretilebiliyor.

---

### Faz 3 — Algı hattı (5-7 gün)

1. **İlk iş: tespit menzilini ölç.** TB3 Waffle Pi'nin kamerasıyla ArUco ve QR
   kodları kaç metreden, hangi açıdan güvenilir okunuyor? Tabloyu çıkar.
   Menzil koridor genişliği için yetersizse kamera çözünürlüğünü SDF'de yükselt
   veya özel bir robot URDF'i yaz — **ama önce ölç, sonra karar ver.**
   Hangi yolu seçersen seç, kararı ve ölçümü `docs/03-perception.md`'ye yaz.
2. ArUco ve QR tespit node'ları. Her tespit için: kod değeri, kamera frame'inde
   poz, `tf2` ile **map frame'e dönüşüm**, zaman damgası, güven değeri.
3. Bay ilişkilendirme: tespiti raf gözüne ata. Mimari bölümündeki iki
   yaklaşımı da uygula, farkı ölç.
4. Dedup: aynı palet bir kez sayılsın. Tolerans eşiğini parametre yap.
5. Tespit kırpıntılarını (image crop) diske kaydet — rapordaki fotoğraf kanıtı
   bunlar olacak.

**Kapı kriteri:** Tek bir koridorda, ground truth'a karşı tespit recall'ı
ölçülmüş ve `docs/03-perception.md`'ye yazılmış. Dedup çalışıyor: robotu aynı
koridordan iki kez geçir, sayı değişmiyor.

---

### Faz 4 — Görev yöneticisi ve kapsama (4-5 gün)

1. **Kapsama rotası planlayıcı.** Haritadan ve raf düzeninden, her gözü en az
   bir kez görecek sıralı viewpoint listesi üret. Rastgele dolaşma değil,
   planlı kapsama. Basit başla (koridor başı-sonu taraması), gerekirse geliştir.
2. Görev yürütücü: rotayı Nav2'ye ver, her viewpoint'te algıyı tetikle,
   ilerlemeyi logla.
3. **Hata yönetimi.** Ulaşılamayan viewpoint → o gözler `not_surveyed`.
   Sessizce atlama yok. Timeout, recovery, ve "vazgeç ve devam et" mantığı.
4. Kapsama raporu: kaç gözden kaçı fiilen görüldü.

**Kapı kriteri:** Tam bir gece turu uçtan uca çalışıyor. Bir koridoru engelle,
kapsama raporunun bunu `not_surveyed` olarak doğru gösterdiğini kanıtla.

---

### Faz 5 — Mutabakat ve ölçüm (5-6 gün)

Projenin kalbi.

1. **Diff motoru.** Sayılan envanter ile mock ERP'yi karşılaştır. Her göz için
   durum: `match / missing / extra / wrong_sku / not_surveyed`.
2. **Güven değeri.** Her bulguya bir güven ata: kaç kez görüldü, hangi
   mesafeden, tespit skoru neydi. Düşük güvenli bulgular raporda ayrı işaretli.
3. **Metrik hesabı.** Enjekte edilen farklara karşı precision, recall, F1.
   Fark tipine göre ayrı ayrı da hesapla — hangi tip farkı iyi, hangisini kötü
   buluyoruz?
4. **Parametre taraması.** En az bir tradeoff eğrisi çıkar. Önerilen: dedup
   tolerans eşiği veya göz başına viewpoint sayısı → precision/recall dengesi.
   Bir fabrika "yanlış alarm mı istersin, kaçan fark mı" sorusuna buradan
   cevap verecek.
5. **Senaryo süiti.** En az 10 farklı seed, her birinde farklı enjekte edilmiş
   farklar. Tek bir koşunun sonucu kanıt değil.

**Kapı kriteri:** `results/` altında 10+ senaryonun sonucu, fark tipine göre
P/R/F1 tablosu, ve en az bir tradeoff eğrisi. **Rapordaki her sayı bir sonuç
dosyasından izlenebilir olmalı.**

---

### Faz 6 — Rapor, CI ve README (4-5 gün)

1. **Gece raporu.** Bir fabrika müdürünün okuyacağı HTML/PDF çıktı:
   - Üstte özet: sayılan göz sayısı, kapsama %, bulunan fark sayısı
   - Fark tablosu: konum, beklenen, sayılan, durum, güven, **fotoğraf kanıtı**
   - Harita görseli: farkların depoda nerede kümelendiği
   - `not_surveyed` bölümü ayrı ve görünür
2. **Docker.** `docker compose up` ile tam sim + navigasyon ayağa kalksın.
   Robotik repolarında bunu yapan çok az kişi var; çalıştırılabilir bir repo
   portföyde ciddi fark yaratıyor.
3. **CI (GitHub Actions).** `colcon build` + unit testler + headless sim smoke
   test. Yeşil badge. Bu da nadir ve ciddi bir sinyal.
4. **İleri seviye README** — ayrı bölüm, aşağıda.

**Kapı kriteri:** README şartnamesindeki 12 maddenin hepsi var, CI yeşil,
`docker compose up` temiz bir makinede çalışıyor.

---

## 5. README şartnamesi

Bu bölüm pazarlık konusu değil; "ileri seviye README" ile kastedilen tam olarak bu.
README **İngilizce** ve şu sırayla:

1. **Başlık + tek cümlelik değer önermesi.** Ne yaptığı ve neden önemli olduğu.
2. **Hero demo GIF** — kıvrımın üstünde. Robot koridorda ilerliyor, tespitler
   üstüne çiziliyor. Bir insanın repoyu anlamak için harcadığı ilk 5 saniye bu.
3. **Badge'ler** — ROS 2 Humble, CI status, license.
4. **Problem (3 cümle)** — elle sayımın maliyeti. Pazarlama dili yok, olgu.
5. **Key results tablosu** — kıvrımın hemen altında, lafı uzatmadan:
   discrepancy detection precision/recall/F1, coverage %, tur süresi, senaryo sayısı.
6. **Architecture** — Mermaid diyagramı: node'lar, topic'ler, veri akışı.
   Paket paket ne yaptığı.
7. **Quickstart** — `docker compose up` ve üç komut. Çalışmazsa README yalan söylüyor.
8. **How it works** — modül modül, **zor problemleri adıyla anarak**: dedup,
   okluzyon, frame dönüşümleri, bay ilişkilendirme. Bu bölüm "bu insan
   problemi gerçekten anlamış mı" sorusunun cevabı.
9. **Evaluation methodology** — ground truth nasıl üretiliyor, senaryolar nasıl
   kuruluyor, metrikler nasıl hesaplanıyor. **Tekrarlanabilirliğin kanıtı bu bölüm.**
10. **Design decisions & tradeoffs** — tablo halinde: ne seçildi, alternatif
    neydi, neden. ArUco neden OCR yerine? Humble neden Jazzy yerine (EOL
    tarihleriyle)? SQLite neden Postgres yerine? **Reddedilen seçenekleri de yaz.**
11. **Limitations** — dürüstçe: simülasyon, tek robot, fiducial'a bağımlılık,
    sim2real açığı ölçülmedi, ışık/kir/hasarlı etiket modellenmedi.
12. **Roadmap** — gerçekçi sonraki adımlar.

README'de **olmayacak** şeyler: abartılı iddia, "revolutionary/cutting-edge"
gibi kelimeler, sonuç dosyasında karşılığı olmayan sayı, çalışmayan quickstart.

---

## 6. Yasaklar

1. **Çalıştırmadığın kod için "çalışıyor" deme.** "Çalışması lazım" yok.
2. **Hata aldığında ham çıktıyı göster**, sonra yorumla. Özetleme.
3. **Sonuç dosyasında olmayan sayıyı rapora veya README'ye yazma.** Hatırlanan,
   tahmin edilen, "yaklaşık" sayı yok.
4. **Kapsama boşluğunu sessizce gizleme.** Ulaşılamayan göz `not_surveyed`'dir,
   yok sayılmaz. Bu kural projenin dürüstlük omurgası.
5. **Tek senaryonun sonucuna dayanarak metrik yayınlama.** En az 10 seed.
6. **Deney tasarımını koşu ortasında değiştirme.** Gerekiyorsa dur, gerekçeyi
   söyle, onay al, baştan koş.
7. **Bir seferde 150 satırdan fazla kod yazıp sonra çalıştırma.** Küçük parça
   yaz, çalıştır, doğrula, devam et. ROS 2'de bu özellikle önemli: launch ve
   TF hataları ancak çalıştırınca ortaya çıkıyor.
8. **Faz atlamak yok.** Kapı kriteri geçmeden ilerleme.
9. **`sudo rosdep` ve sistem paketlerini sormadan kurma.** Ne kuracağını önce söyle.

---

## 7. Repo yapısı

```
.
├── CLAUDE.md
├── README.md                  # İngilizce, şartnameye göre
├── LICENSE                    # MIT
├── docker-compose.yml
├── Dockerfile
├── .github/workflows/ci.yml   # colcon build + test + headless smoke test
├── docs/
│   ├── 00-environment.md
│   ├── 03-perception.md       # tespit menzili ölçümleri, robot kararı
│   ├── architecture.md
│   └── gunluk.md              # Türkçe öğrenme günlüğü
├── src/
│   ├── nightcount_bringup/
│   ├── nightcount_sim/
│   ├── nightcount_nav/
│   ├── nightcount_perception/
│   ├── nightcount_mission/
│   ├── nightcount_reconcile/
│   ├── nightcount_report/
│   └── nightcount_eval/
├── scenarios/                 # scenario.yaml dosyaları
├── results/                   # JSON metrikler — git'e GİRİYOR
├── maps/
└── assets/                    # GIF, grafikler, örnek rapor
```

## 8. Git disiplini

- Her faz kapısında commit. Conventional commits (`feat:`, `fix:`, `docs:`, `test:`).
- Commit mesajları İngilizce.
- `results/*.json` git'e **giriyor** — tekrar üretilebilirliğin kanıtı.
- Büyük video/bag dosyaları, build çıktıları, harita PGM'leri `.gitignore`'da
  (örnek bir harita hariç).
- Branch'lerde çalış, faz bitince main'e merge. GitHub'da temiz bir history
  ve anlamlı PR'lar da portföyün parçası.
