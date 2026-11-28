# Muninn Kanıt

**Kurumun hafızasında kim, neyi, ne zaman değiştirdi? Solana'da imzalı kanıt. İçerik şirkette kalır.**

**Canlı demo:** https://aliandacerdass.github.io/muninn-kanit/
Sayfa tarayıcı içi simülasyondur: programın kuralları birebir uygulanır, imzalar gerçek Ed25519, parmak izleri gerçek SHA-256 ve Python tarafıyla aynıdır. Gerçek Anchor programı, testleri ve Solana üzerinde uçtan uca akış bu repodadır (bkz. Çalıştırma).

[Muninn](https://muninnhq.com), şirketlere uzman onaylı ortak bir hafıza veriyor: bilgiler bir "Hafıza Ağacı"nda düğüm düğüm durur, uzmanlar ekler, düzeltir, onaylar. Muninn Kanıt bu hafızaya bir **kanıt katmanı** ekler: her uzman değişikliği, uzmanın kendi anahtarıyla Solana'ya imzalı bir kayıt olarak yazılır.

## Sorun

Bir uzman şirketin bilgi tabanında "K-12 kalıbında çevrim süresi 42 sn" kaydını "45 sn" yaptı. Üç ay sonra hatalı parti çıktı. Şu sorular sorulur:

- Bu değişikliği **gerçekten kim** yaptı?
- **Tam olarak neyi** değiştirdi, önceki hali neydi?
- **Ne zaman** yaptı?
- Veritabanı sonradan **gizlice** değiştirildi mi?

Bugün bu soruların cevabı, aynı veritabanının kendi günlüğündedir. Veritabanına erişen biri günlüğü de değiştirebilir. Denetlenen taraf kendi raporunu yazar.

## Çözüm

1. **Kim:** Her uzmanın kendi cihazında bir Solana anahtarı var. Kurum yöneticisi bu anahtarı zincirde kuruma bağlar. Her değişikliği uzman bu anahtarla imzalar.
2. **Ne:** Kaydın içeriği zincire çıkmaz. Zincire yalnız 32 baytlık bir **parmak izi** yazılır: `sha256(tuz ‖ kayıt)`. İçerik değişirse parmak izi değişir.
3. **Ne zaman:** Zaman damgasını ve sürüm numarasını Solana programı yazar. Kimse geriye dönük değiştiremez.
4. **Gizli değişiklik:** Her yeni sürüm, zincirdeki bir önceki parmak izini göstermek zorunda. Veritabanı gizlice değiştirildiyse parmak izi tutmaz. Ekran kaydı kırmızıya boyar ve program o kaydın üstüne yeni sürüm yazılmasını reddeder.

## Zincirde ne var, ne yok

| Zincirde VAR | Zincirde YOK |
|---|---|
| Kaydın parmak izi (32 bayt) | Kaydın metni |
| Uzmanın açık anahtarı ve imzası | Uzmanın adı, kurumun adı |
| Sürüm numarası, zaman, eylem (oluştur/düzenle/onayla/reddet/taşı/sil) | Ham kayıt kimliği (özet olarak gider) |

**KVKK:** Silme talebinde içerik ve kayda özel tuz cihazdan silinir. Zincirde kalan parmak izi artık hiçbir içerikle eşleştirilemez. Kayıt zincirde "silindi" olarak donar.

## Neden Solana

- **Ucuz:** Her değişiklik ~0,000005 SOL işlem ücreti tutar. Kayıt başına bir kez ~0,0015 SOL kira ödenir. Değişiklik geçmişi hesapta değil olay günlüğünde (`ChangeRecorded`) durduğu için ek kira yok. Hesap için bkz. [docs/MALIYET.md](docs/MALIYET.md).
- **Hızlı:** Uzman "Kaydet"e bastığında kanıt yaklaşık bir saniyede onaylanır.
- **İmza = kimlik:** Solana işlemi zaten bir Ed25519 imzasıdır. Ayrı bir imza altyapısı kurmak gerekmez.
- **Tarafsız:** Ne Muninn ne de şirketin BT ekibi kaydı geriye dönük değiştirebilir. Denetçi, müşteri ya da başka bir şirket, Muninn'e güvenmek zorunda kalmadan doğrulayabilir.

## Mimari

```
 Uzmanın cihazı (Muninn)                                Solana
 ┌────────────────────────────────┐            ┌──────────────────────────────┐
 │ Hafıza Ağacı (SQLite)          │            │ muninn_ledger programı       │
 │  dallar + kayıtlar + kayıt tuzu│            │  Org        ["org", yönetici]│
 │                                │  imzalı    │  Expert     ["expert", org,  │
 │ kanit servisi                  │  işlem     │              anahtar]        │
 │  1. önceki parmak izi          │ ─────────► │  RecordHead ["record", org,  │
 │  2. yeni parmak izi            │            │              sha256(id)]     │
 │  3. uzman anahtarıyla imzala   │            │  olay: ChangeRecorded        │
 │  4. zincir onaylarsa DB'ye yaz │ ◄───────── │  (sürüm, eylem, önceki/yeni  │
 │ Doğrula: DB ↔ zincir           │   okuma    │   parmak izi, uzman, zaman)  │
 └────────────────────────────────┘            └──────────────────────────────┘
```

Ayrıntı: [docs/MIMARI.md](docs/MIMARI.md) · Tehdit modeli: [docs/TEHDIT_MODELI.md](docs/TEHDIT_MODELI.md)

## Program

`programs/muninn_ledger` (Anchor 1.1.2):

| Talimat | Kim imzalar | Ne yapar |
|---|---|---|
| `init_org(name_hash)` | yönetici | Kurumu açar (ad özet olarak). |
| `add_expert(key, role)` | yönetici | Uzmanın anahtarını kuruma bağlar. |
| `revoke_expert()` | yönetici | Uzmanın yetkisini alır. Eski değişiklikleri onun adına kalır. |
| `record_change(record_id, action, prev_hash, new_hash)` | aktif uzman | `prev_hash` zincirdeki son parmak iziyle eşleşmeli. Sürüm +1, olay yayınlanır. |

Reddedilen durumlar: eski parmak izi üstüne yazma (`StaleHead`), yetkisi alınmış uzman (`ExpertInactive`), kuruma kayıtlı olmayan ya da başka kurumun anahtarı, yönetici olmayanın uzman eklemesi, ikinci kez oluşturma, KVKK ile silinmiş kaydı değiştirme, bilinmeyen eylem.

## Çalıştırma

Gerekenler: Solana CLI, Anchor 1.1.2, Surfpool, Rust, [uv](https://docs.astral.sh/uv/).

```bash
# 1. Program ve testleri
anchor build
cargo test -p muninn_ledger          # 9 LiteSVM testi

# 2. Yerel Solana (devnet'in kopyası) ve programı yükle
surfpool start -n devnet --ci --no-deploy
solana program deploy target/deploy/muninn_ledger.so \
  --program-id target/deploy/muninn_ledger-keypair.json --url http://127.0.0.1:8899

# 3. Muninn tarafı: testler, demo verisi, ekran
cd kanit
uv run pytest                        # 8 test (4'ü yerel Solana üzerinde uçtan uca)
uv run kanit setup                   # kurum + uzmanlar + demo hafıza ağacı
uv run kanit serve                   # http://127.0.0.1:8787
```

Devnet için: `uv run kanit setup --rpc https://api.devnet.solana.com`.

Canlı simülasyonu yerelde üretmek için: `bash scripts/build-site.sh` (çıktı `site/`). GitHub Pages her push'ta otomatik yayınlar. Uzman anahtarları repoda değil, `~/.config/muninn-kanit/` altında durur.

## Demo (60 saniye)

1. Ekranda "Bursa Kalıp A.Ş."nin hafıza ağacı var. Her kayıt "✓ Zincirle eşleşiyor" diyor, son imzalayanı ve sürümü gösteriyor.
2. Ayşe bir kaydı düzenler. Yeni sürüm Ayşe'nin anahtarıyla imzalanır, "Zincir geçmişi"nde v1 → v2 görünür, Explorer'da işlem açılır.
3. **Saldırı simülasyonu:** Biri veritabanını uygulamayı atlayarak gizlice değiştirir. Kart kırmızıya döner: "Bu metni hiçbir yetkili uzman imzalamadı." Ayşe bu kaydı düzenlemeye çalışırsa zincir reddeder.
4. Yönetici Mehmet'in yetkisini alır. Mehmet'in yeni değişikliği zincirde reddedilir, eski imzaları kayıtta kalır.
5. "Zincirde ne var?" kutusu: metin, isimler ve kimlikler zincirde yok, yalnız parmak izleri var.

## Sınırlar (dürüst not)

- Kanıt, **imzalayan anahtarı** gösterir. Anahtar çalınırsa, yönetici yetkiyi alana kadar çalan kişi o uzman adına imza atabilir. Bu yüzden yetki alma zincirde anında geçerlidir.
- Zincir **içeriğin doğru olduğunu** kanıtlamaz. Kanıtladığı şey, bu içeriği hangi yetkili uzmanın, ne zaman imzaladığıdır.
- Demo, Muninn-Core'un şemasının küçük bir kopyası üzerinde çalışır. Gerçek Muninn'e taşımak için Muninn'in "veri cihazdan çıkmaz" kuralına "parmak izi istisnası" eklemek gerekir. Bu ortak kurucu kararıdır.

## Yol haritası

- Muninn-Core motoruna `kanit` modülü olarak eklenmek (aynı dil ve şema deseni).
- İşlem ücretini kurumun ödemesi (Kora ile ücret sponsorluğu): uzmanın cüzdanında SOL tutması gerekmez.
- Toplu mühürleme: binlerce değişikliği tek işlemde Merkle köküyle mühürlemek.
- Dış doğrulayıcı sayfası: denetçi, kayıt metnini ve tuzu alıp zincirden kendisi doğrulasın.

## Lisans

MIT, bkz. [LICENSE](LICENSE).
