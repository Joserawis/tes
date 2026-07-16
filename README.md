# DCBot - Discord Economy Bot

Bot Discord Python dengan sistem ekonomi, jabatan kerja, toko, casino, dan admin tools.
Mendukung **slash commands** (`/`) dan **prefix** (`!`).

## Fitur

- **Ekonomi**: saldo, kerja (30 detik cooldown), profile, rob, daily, transfer, leaderboard
- **Jabatan**: promosi berdasarkan **jumlah kerja** (bukan EXP)
- **Toko**: boost kerja, cooldown reduce, lucky charm, tiket kerja
- **Casino**: Slot, Coinflip, Roulette, Blackjack
- **Admin**: add/remove/set uang, set jabatan, add kerja, reset cooldown, give item

- **Prefix per-server**: admin bisa ganti prefix khusus server pakai `/setprefix`
- Error handling: command yang gagal (bukan admin, argumen salah, dll) kasih pesan jelas, bukan diem

## Setup Lokal

1. Buat bot di https://discord.com/developers/applications
2. Di tab **Bot**, aktifkan **Message Content Intent** dan **Server Members Intent**
3. Undang bot ke server dengan scope `bot applications.commands` dan permission secukupnya
4. Install & jalankan:

```bash
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env`:
```
DISCORD_TOKEN=token_bot_kamu
ADMIN_IDS=discord_user_id_kamu
```

```bash
python bot.py
```

Slash commands global bisa butuh sampai ~1 jam buat muncul. Buat testing cepat, isi `GUILD_ID` di `.env` dengan ID server kamu — slash command langsung muncul instan di server itu.

## Deploy ke Railway

1. Push repo ini ke GitHub (pastikan `.env` **tidak** ikut ke-commit — sudah di-`.gitignore`)
2. Di Railway: **New Project** → **Deploy from GitHub repo** → pilih repo ini
3. Railway otomatis kebaca `railway.json` + `Procfile` dan jalanin `python bot.py`
4. Buka tab **Variables**, isi minimal:
   - `DISCORD_TOKEN`
   - `ADMIN_IDS`
5. **PENTING — biar data (saldo, jabatan, dll) gak ke-reset tiap redeploy:**
   - Filesystem Railway itu *ephemeral*, artinya file `data/economy.db` hilang tiap kali kamu deploy ulang
   - Tambah **Volume** di Railway (tab **Settings** → **Volumes**), mount ke path misalnya `/data`
   - Tambah variable `DB_PATH=/data/economy.db`
   - Setelah itu database bakal persist walau redeploy berkali-kali
6. Deploy. Cek tab **Logs**, harusnya muncul `✅ Bot online sebagai ...`

Bot ini jenisnya **worker** (bukan web service) — dia gak buka port HTTP, jadi gak perlu di-generate domain di Railway. Kalau Railway nanya soal healthcheck/port, biarkan default/kosong.

## Perintah Utama

| Slash | Prefix | Deskripsi |
|-------|--------|-----------|
| `/profile` | `!profile` | Profil lengkap + total kerja |
| `/kerja` | `!kerja` | Kerja (cooldown 30 detik) |
| `/rob @user` | `!rob @user` | Rampok player lain |
| `/roulette` | `!roulette` | Roulette merah/hitam/hijau/angka |
| `/addduit` | `!addduit` | [Admin] tambah uang |

## Promosi Jabatan (berdasarkan kerja)

| Jabatan | Gaji | Kerja dibutuhkan |
|---------|------|------------------|
| 😴 Pengangguran | 50-100 | 0 |
| 🗑️ Mulung | 120-250 | 100 |
| ⛏️ Nambang | 250-500 | 500 |
| 💎 Mining | 500-1.000 | 1.000 |
| 👷 Supervisor | 1.000-2.000 | 2.500 |
| 📋 Manager | 2.000-4.000 | 5.000 |
| 👔 CEO | 4.000-8.000 | 10.000 |

## Admin Commands

Butuh `ADMIN_IDS` di `.env` atau role Administrator di server.

- `/addduit @user jumlah` — tambah uang
- `/removeduit @user jumlah` — kurangi uang
- `/setduit @user jumlah` — set saldo
- `/setjabatan @user level` — set jabatan (0-6)
- `/addkerja @user jumlah` — tambah hitungan kerja
- `/resetcooldown @user [kerja/rob/daily/semua]`
- `/giveitem @user item_id jumlah`
- `/resetuser @user` — reset data player
