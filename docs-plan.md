# Rencana AI Cuaca Lokal — Spesialis Pantau Cuaca

Perintah Sayang 2026-12-11: AI lokal khusus pantau cuaca, tanpa fitur lain (bukan coding, bukan chat umum).

## Tujuan
Satu AI kecil yang kerjanya cuma satu: memantau cuaca di titik rumah Sayang (Sukaratu, Cilebar, Karawang), memberi vonis peluang hujan per jam, dan belajar dari observasi lapangan Sayang supaya makin akurat.

## Bahan yang sudah ada
- Data per jam semua sumber: `data-per-jam.md`
- Kalibrasi + observasi lapangan ratusan entri: `kalibrasi-cuaca.md`
- Simulasi fisika baku (gradien sentral): `simulasi-fisika-baku.py`
- Tarikan gabungan Open-Meteo hemat kuota: `scripts/om-tarik.py` + `om-cache.json`
- ECMWF IFS/AIFS langsung, radar RainViewer, satelit Himawari

## Bentuk AI-nya
Bukan model bahasa besar. Model kecil khusus angka (klasifikasi/regresi):
- Input: peluang hujan tiap sumber, mm model ECMWF/GFS/ICON, CAPE, kelembapan lapis 850/700/500, tren tekanan, radar ada/tidak gema, jam, musim.
- Output: peluang hujan terkoreksi per jam (0–100%) + petir + rasa panas.
- Belajar: tiap observasi Sayang (Mendung/Hujan/dll) jadi label benar/salah untuk melatih ulang bobot sumber.

## Tahap
1. **Dataset**: rapikan data-per-jam + kalibrasi jadi tabel latih (fitur per jam + label observasi).
2. **Model v1**: regresi logistik / gradient boosting kecil (ringan, jalan di HP/STB). Nilai akurasi lawan vonis sekarang (rapor ~61%).
3. **Aplikasi Android**: tarik data, jalankan model lokal (offline untuk analisis), tampil grafik persen per jam + kalender, tombol survei observasi.
4. **Belajar terus**: observasi baru masuk, model dilatih ulang berkala; bobot sumber berubah mengikuti rapor.
5. **Opsional STB**: versi server kecil di STB B860H buat pantau 24 jam + kirim kabar.

## Aturan jujur
- Data basi (>2 jam / STALE) dilabeli BASI, tidak diklaim segar.
- Observasi Sayang menang atas prakiraan.
- Angka peluang selalu dengan konteks, bukan angka mentah lebay.
- Rumah tidak pernah rob — tidak ada peringatan rob.

## Keputusan yang masih perlu dari Sayang
- Jalan di HP, STB, atau dua-duanya.
- Nama AI-nya.
- Mulai dari dataset dulu atau langsung aplikasi.
