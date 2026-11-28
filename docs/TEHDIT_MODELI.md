# Tehdit modeli

| Saldırgan ne yapmak ister | Ne olur | Neden |
|---|---|---|
| Veritabanını gizlice değiştirmek (BT yöneticisi, sızan biri) | Kayıt "kurcalanmış" görünür. Üstüne yeni sürüm yazılamaz (`StaleHead`). | Yerel parmak izi zincirdekiyle eşleşmez. |
| Geçmişi yeniden yazmak | Mümkün değil. | Olaylar Solana işlem günlüğünde. Sürüm numarası program tarafından artırılır. |
| Başka bir uzman adına değişiklik yapmak | Reddedilir. | İmza, uzmanın kendi anahtarıyla atılır. Anahtar uzmanın cihazında durur. |
| Kuruma kayıtlı olmayan bir anahtarla yazmak | Reddedilir. | `Expert` hesabı `["expert", org, anahtar]` ile türetilir. Yoksa işlem geçmez. |
| Başka bir kurumun uzmanıyla yazmak | Reddedilir. | Uzman hesabı kurum adresine bağlıdır. |
| Yetkisi alınmış uzmanla yazmak | Reddedilir (`ExpertInactive`). | Yönetici `revoke_expert` ile anında kapatır. |
| Yönetici olmadan uzman eklemek | Reddedilir. | `Org.admin` imzası gerekir. |
| Zincirden içeriği okumak | Okuyamaz. | Zincirde yalnız tuzlu parmak izi var. Tuz cihazdadır. |
| KVKK ile silinmiş kaydı geri getirmek | Mümkün değil. | İçerik ve tuz silinir. Kayıt zincirde donar (`RecordErased`). |

## Kapsam dışı (dürüst sınırlar)

- **Anahtar hırsızlığı:** Uzmanın cihazı ele geçirilirse, yetki alınana kadar o uzman adına imza atılabilir. Hafifletme: yönetici yetkiyi anında alır, eski imzalar yine görünür kalır.
- **Yönetici anahtarı:** Yönetici kötü niyetliyse sahte bir uzman ekleyebilir. Ama bu ekleme de zincirde, zamanıyla birlikte görünür. İleride yönetici bir çoklu imza hesabı (Squads) olabilir.
- **İçeriğin doğruluğu:** Zincir yanlış bilginin yanlış olduğunu bilemez. Kanıtladığı şey, onu kimin ve ne zaman imzaladığıdır.
- **Uygulama hiç çağrılmazsa:** Biri veritabanına yeni bir kayıt eklerse kayıt "zincirde yok" olarak görünür. Bu da bir alarmdır.
