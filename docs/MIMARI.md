# Mimari

## Parçalar

| Parça | Yer | Görev |
|---|---|---|
| `muninn_ledger` | `programs/muninn_ledger/` (Anchor, Rust) | Kurum, uzman ve kayıt başı hesapları. Değişiklik kuralları. |
| `fingerprint.py` | `kanit/src/kanit/` | `sha256(tuz ‖ kanonik{id, node_id, text, status})`, kayıt kimliği özeti |
| `chain.py` | `kanit/src/kanit/` | `solders` ile işlem kurma ve imzalama, JSON-RPC, olay okuma |
| `store.py` | `kanit/src/kanit/` | Muninn-Core şemasının alt kümesi: `nodes`, `decisions` ve tuzlar için `kanit_salts` |
| `service.py` | `kanit/src/kanit/` | Değişikliği önce zincire, sonra veritabanına yazar. Doğrulama ve geçmiş |
| `web.py` + `static/index.html` | `kanit/src/kanit/` | Demo ekranı (FastAPI, yalnız 127.0.0.1) |

## Bir değişikliğin yolu

1. Uzman ekranda kaydı düzenler.
2. Servis, veritabanındaki **mevcut** kaydın parmak izini hesaplar (`prev`). Ardından yeni halin parmak izini hesaplar (`new`).
3. `record_change(sha256(id), eylem, prev, new)` işlemi uzmanın anahtarıyla imzalanır.
4. Program kontrol eder:
   - Uzman bu kurumda kayıtlı ve aktif mi?
   - `prev`, zincirdeki son parmak izine eşit mi?
5. Onaylanırsa sürüm artar ve `ChangeRecorded` olayı yazılır. **Ancak bundan sonra** veritabanı güncellenir.
6. Zincir reddederse veritabanına dokunulmaz.

## Doğrulama

`verify(id)` yerel kaydın parmak izini hesaplar ve zincirdeki `RecordHead.head_hash` ile karşılaştırır:

| Sonuç | Anlamı |
|---|---|
| `ok` | Birebir aynı. Son sürüm, imzalayan ve zaman ekranda. |
| `tampered` | Veritabanı, imzalı bir değişiklik olmadan değiştirilmiş. |
| `erased` | KVKK ile silinmiş. |
| `unanchored` | Bu kayıt zincirde hiç yok. |

`history(id)` kayıt hesabına dokunan işlemleri `getSignaturesForAddress` ile bulur ve her işlemin günlüğündeki `ChangeRecorded` olayını çözer. Böylece kimin, ne zaman, hangi parmak izinden hangisine geçtiği listelenir.

## Neden "önce zincir, sonra veritabanı"

Sıra tersine olsaydı, zincirin reddettiği bir değişiklik veritabanında kalabilirdi. Şimdiki sırada veritabanındaki her onaylı içeriğin zincirde imzalı bir karşılığı vardır. Karşılığı yoksa bu "kurcalanmış" demektir.

## Muninn-Core ile ilişki

`store.py` şeması Muninn-Core'un `motor/src/muninn/db.py` tablolarının alt kümesidir. Muninn-Core'da da her kayıt yazımı tek noktadan (`Store._set`) geçer. Entegrasyon bu noktaya `kanit` çağrısı eklemekle yapılır.
