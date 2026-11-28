# Sunum notları (sade anlatım)

## Tek cümle

> Muninn şirketin uzman bilgisini saklıyor. Muninn Kanıt, bu bilgide kimin neyi ne zaman değiştirdiğini Solana'da imzalı olarak kanıtlıyor. Bilginin kendisi şirketten çıkmıyor.

## Bir benzetmeyle

Noter düşün. Bir belgeyi notere götürürsün. Noter belgenin içeriğini saklamaz ama "bu belge bu kişi tarafından şu tarihte imzalandı" diye mühür basar. Sonra biri belgeyi değiştirirse mühürle uyuşmaz.

Muninn Kanıt bu noterin dijital ve otomatik hali:

- **Noterin defteri = Solana.** Kimse geriye dönük silemez, değiştiremez.
- **Mühür = parmak izi.** Metnin kendisi değil, metinden üretilen 64 karakterlik bir kod. Metin bir harf değişse kod tamamen değişir.
- **İmza = uzmanın anahtarı.** Her uzmanın bilgisayarında kendine ait bir dijital imza anahtarı var.

## Neden blockchain? (jüri kesin soracak)

Normal bir veritabanının da günlüğü var. Ama o günlüğü veritabanını yöneten kişi değiştirebilir. Denetlenen taraf kendi raporunu yazmış olur.

Blockchain'deki kaydı ise:

1. Şirketin BT ekibi de, Muninn de değiştiremez.
2. Dışarıdan biri (denetçi, müşteri, mahkeme) Muninn'e güvenmeden kontrol edebilir.
3. Kimin imzaladığı matematiksel olarak kesindir.

## Neden Solana?

- **Ucuz:** Bir değişikliğin kanıtı 0,000005 SOL. Yılda 1 milyon değişiklik 5 SOL ücret tutar.
- **Hızlı:** Uzman "Kaydet"e basar, kanıt yaklaşık bir saniyede onaylanır. Kimse beklemez.
- **İmza zaten içinde:** Solana'da her işlem bir dijital imzadır. Ayrıca imza altyapısı kurmaya gerek yok.

## Gizlilik nasıl korunuyor?

- Zincirde metin yok, sadece parmak izi var.
- Her kayda gizli bir "tuz" eklenir. Böylece "K-12 çevrim süresi 42 sn" gibi kısa bir metni tahmin edip parmak izini eşleştirmek de mümkün olmaz.
- KVKK silme talebinde metin ve tuz silinir. Zincirdeki parmak izi artık hiçbir şeyle eşleşmez. Zincirde sadece "silindi" kaydı kalır.

## 60 saniyelik demo akışı

1. "Bu Bursa Kalıp A.Ş.'nin hafıza ağacı. Her kaydın yanında yeşil tik var: zincirdeki imzalı sürümle birebir aynı."
2. "Ayşe bir kaydı düzeltiyor." *(Düzenle, sonra Kaydet ve imzala)* "Zincir geçmişinde v2'yi Ayşe imzaladı, saati de burada. Explorer'da herkes görebilir."
3. "Şimdi biri veritabanına gizlice girip çevrim süresini 52 saniye yapıyor." *(Saldırı simülasyonu)* "Kart kırmızı oldu: bu metni hiçbir yetkili uzman imzalamadı. Ayşe bile bu kaydın üstüne yazamıyor, zincir reddediyor."
4. "Mehmet işten ayrıldı, yönetici yetkisini alıyor." *(Yetkiyi al)* "Mehmet artık imza atamaz. Ama geçmişte attığı imzalar kayıtta kalır."
5. "Zincirde ne var? Parmak izi, imza, zaman. Metin, isim, kimlik yok."

## Jüriye hazır cevaplar

| Soru | Cevap |
|---|---|
| Uzmanın bilgisayarı çalınırsa? | Yönetici yetkisini anında alır, sonraki imzalar reddedilir. Eski imzalar görünür kalır, hangisinin çalındıktan sonra atıldığı zamandan anlaşılır. |
| Blockchain'e veri gidiyor, KVKK? | Kişisel veri gitmiyor. Metin ve isimler şirkette kalıyor. Zincirde yalnız geri çevrilemez parmak izi var. Silmede tuz yok edilir. |
| Bu sadece bir log değil mi? | Log'u, logu tutan kişi değiştirebilir. Bunu değiştiremez, dışarıdan doğrulanabilir ve imza kişiye bağlı. |
| Kim öder? | Şimdilik uzmanın anahtarı küçük bir ücret öder. Sonraki adımda ücreti kurum öder (Solana'da ücret sponsorluğu), uzman SOL görmez. |
| Muninn'in kendisinde var mı? | Muninn-Core'un şemasıyla aynı yapıda yazdık. Bir sonraki adım, Muninn motoruna modül olarak eklemek. |
| Ölçek? | Değişiklik başı 0,000005 SOL. Kayıt başına bir kez 0,0015 SOL depozito. Büyük kurumlar için toplu mühürleme yolu var (docs/MALIYET.md). |

## Kelime listesi (lazım olursa)

- **Parmak izi (hash):** Metinden üretilen sabit uzunlukta kod. Geri çevrilemez.
- **Tuz (salt):** Parmak izine eklenen gizli rastgele değer. Tahmini engeller.
- **Anahtar (keypair):** Dijital imza atmaya yarayan, uzmana ait gizli/açık anahtar çifti.
- **Program:** Solana'daki kural makinesi. Bizimki `muninn_ledger`.
- **Devnet:** Solana'nın gerçek parayla çalışmayan deneme ağı.
- **Explorer:** Solana'daki her işlemi herkesin görebildiği site.
