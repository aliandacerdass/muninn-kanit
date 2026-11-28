# Maliyet hesabı

Kaynak: `getMinimumBalanceForRentExemption` (28 Kasım 2026, devnet ve mainnet aynı: 5080 lamport/bayt). 1 SOL = 1.000.000.000 lamport.

| Kalem | Boyut | Ne zaman | Maliyet |
|---|---|---|---|
| İşlem ücreti (1 imza) | | her değişiklikte | 5.000 lamport = 0,000005 SOL |
| `Org` hesabı | 85 bayt | kurum başına bir kez | 1.082.040 lamport ≈ 0,0011 SOL |
| `Expert` hesabı | 99 bayt | uzman başına bir kez | 1.153.160 lamport ≈ 0,0012 SOL |
| `RecordHead` hesabı | 162 bayt | kayıt başına bir kez | 1.473.200 lamport ≈ 0,0015 SOL |
| Değişiklik geçmişi (`ChangeRecorded` olayı) | işlem günlüğünde | her değişiklikte | ek kira yok |

Kira bir depozitodur: hesap kapatılırsa geri alınır.

## Örnek: orta ölçekli bir fabrika, bir yıl

50 uzman, 10.000 hafıza kaydı, yılda 200.000 değişiklik (günde ~550):

| Kalem | Hesap | SOL |
|---|---|---|
| Kurum | 1 × 0,0011 | 0,0011 |
| Uzmanlar | 50 × 0,0012 | 0,058 |
| Kayıtlar (bir kez, depozito) | 10.000 × 0,0015 | 14,7 |
| Değişiklikler (yıllık) | 200.000 × 0,000005 | 1,0 |

**Her değişikliğin kanıtı 0,000005 SOL tutar.** Yılda 1 milyon değişiklik bile 5 SOL ücret demek.

## Ölçek için sonraki adım

En büyük kalem, kayıt başına açılan hesabın depozitosu. Bu hesap, "önceki parmak izi zincirdekiyle eşleşmeli" kuralını zincirin kendisinin uygulamasını sağlıyor. Çok büyük kurumlar için iki yol var:

- **Toplu mühürleme:** Binlerce değişikliğin Merkle kökü tek bir işlemle yazılır. Kayıt başına hesap gerekmez. Sürekliliği zincir değil doğrulayıcı kontrol eder.
- **Sıkıştırılmış hesaplar:** Kayıt başını Merkle ağacında tutmak. Depozito neredeyse sıfıra iner.
