import os
import csv
import json
import re
import time
from pathlib import Path
from dotenv import load_dotenv
from tqdm import tqdm
from extractors import *

# Load .env
load_dotenv()
API_KEY = os.getenv('YOUTUBE_API_KEY')
if not API_KEY:
    raise RuntimeError("API Key tidak ditemukan. Letakkan di file .env dengan key YOUTUBE_API_KEY")

# Setup
BASE_DIR = Path(__file__).resolve().parent.parent  # /observation/yt
RESULT_DIR = BASE_DIR / 'result'

REGION_CODES = [
    'AE', 'AR', 'AT', 'AU', 'AZ', 'BA', 'BD', 'BE', 'BG', 'BH',
    'BO', 'BR', 'BY', 'CA', 'CH', 'CL', 'CO', 'CR', 'CY', 'CZ',
    'DE', 'DK', 'DO', 'DZ', 'EC', 'EE', 'EG', 'ES', 'FI', 'FR',
    'GB', 'GE', 'GH', 'GR', 'GT', 'HK', 'HN', 'HR', 'HU', 'ID',
    'IE', 'IL', 'IN', 'IQ', 'IS', 'IT', 'JM', 'JO', 'JP', 'KE',
    'KH', 'KR', 'KW', 'KZ', 'LA', 'LB', 'LI', 'LK', 'LT', 'LU',
    'LV', 'LY', 'MA', 'ME', 'MK', 'MT', 'MX', 'MY', 'NG', 'NI',
    'NL', 'NO', 'NP', 'NZ', 'OM', 'PA', 'PE', 'PH', 'PK', 'PL',
    'PR', 'PT', 'PY', 'QA', 'RO', 'RS', 'RU', 'SA', 'SE', 'SG',
    'SI', 'SK', 'SN', 'SV', 'TH', 'TN', 'TR', 'TW', 'TZ', 'UA',
    'UG', 'US', 'UY', 'VE', 'VN', 'YE', 'ZA', 'ZW'
]

def sanitize_filename(channel_title, video_title, max_words=5):
    """
    Gabungkan channel_title + 5 kata pertama dari video_title,
    buat aman untuk nama folder/file.
    """
    # Ambil 5 kata pertama dari judul
    words = video_title.split()[:max_words]
    short_title = ' '.join(words)
    combined = f"{channel_title} {short_title}"
    # Ganti karakter non-alfanumerik/spasi menjadi underscore
    combined = re.sub(r'[^a-zA-Z0-9 ]', '_', combined)
    # Ganti spasi menjadi underscore
    combined = re.sub(r'\s+', '_', combined)
    # Gabungkan underscore berlebih
    combined = re.sub(r'_+', '_', combined)
    # Hilangkan underscore di awal/akhir
    combined = combined.strip('_')
    return combined

def save_identity(folder, base_name, identity):
    """Simpan data identitas video dalam 3 format."""
    # TXT
    with open(folder / f"{base_name}.txt", 'w', encoding='utf-8') as f:
        f.write(f"Username Channel: {identity['channel_title']}\n")
        f.write(f"Judul Video: {identity['title']}\n")
        f.write(f"Waktu Tayang (WIB): {identity['published_at_wib']}\n")
        f.write(f"Likes: {identity['likes']}\n")
        f.write(f"Views: {identity['views']}\n")

    # JSON
    with open(folder / f"{base_name}.json", 'w', encoding='utf-8') as f:
        json.dump({
            'username_channel': identity['channel_title'],
            'judul_video': identity['title'],
            'waktu_tayang_wib': identity['published_at_wib'],
            'likes': identity['likes'],
            'views': identity['views']
        }, f, ensure_ascii=False, indent=2)

    # CSV
    with open(folder / f"{base_name}.csv", 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Username Channel', 'Judul Video', 'Waktu Tayang (WIB)', 'Likes', 'Views'])
        writer.writerow([
            identity['channel_title'],
            identity['title'],
            identity['published_at_wib'],
            identity['likes'],
            identity['views']
        ])

def save_comments(folder, base_name, comments):
    """Simpan data komentar dalam 3 format."""
    # TXT
    with open(folder / f"{base_name}.txt", 'w', encoding='utf-8') as f:
        for c in comments:
            line = (
                f"Username: {c['username']} | "
                f"Komentar: {c['comment']} | "
                f"Like: {c['like_count']} | "
                f"Reply Count: {c['reply_count']} | "
                f"Waktu: {c['published_at_wib']}\n"
            )
            f.write(line)

    # JSON
    with open(folder / f"{base_name}.json", 'w', encoding='utf-8') as f:
        json.dump(comments, f, ensure_ascii=False, indent=2)

    # CSV
    with open(folder / f"{base_name}.csv", 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Username', 'Comment', 'Like Count', 'Reply Count', 'Published At (WIB)'])
        for c in comments:
            writer.writerow([
                c['username'],
                c['comment'],
                c['like_count'],
                c['reply_count'],
                c['published_at_wib']
            ])

def process_video(youtube, video_id, region_code='XX'):
    """Ambil data satu video, simpan hasilnya. Return True jika berhasil."""
    # Detail video
    details = get_video_details(youtube, video_id)
    if not details:
        print("  [!] Video tidak ditemukan / private / dihapus. Dilewati.")
        return False

    # Tentukan folder & nama
    base_name = sanitize_filename(details['channel_title'], details['title'])
    folder_name = f"{region_code}_{base_name}"
    folder_path = RESULT_DIR / region_code / folder_name
    folder_path.mkdir(parents=True, exist_ok=True)   # timpa jika ada

    identity_base = f"_{folder_name}_identity"
    comments_base = f"_komentar_{folder_name}"

    # Simpan identitas
    save_identity(folder_path, identity_base, details)

    # Ambil komentar
    print(f"  Mengambil komentar...")
    comments = get_comments_for_video(youtube, video_id, details['comment_count'])
    save_comments(folder_path, comments_base, comments)
    print(f"  Berhasil: {len(comments)} komentar disimpan di {folder_path}")
    return True

def direktorat(youtube):
    while True:
        print(REGION_CODES)
        pilihan = input(str("\nsilahkan kode pilih kode negaranya atau semua\n1. pilih negara\n2. pilih semua\n:")).strip()
        if pilihan == "2":
            targets = REGION_CODES
            print(f"akan diproses {len(targets)} negara ...")
        elif pilihan == '1':
            kode = input("silahkan masukkan kode negara:\n;").strip()
            if kode not in REGION_CODES:
                print('kode anda tidak valid')
                continue
            targets = [kode]
        else:
            print("pilih 1 atau 2 saja\n")
            continue
        #proses ya
        for rc in targets:
            trend = get_trending_videos(youtube, max_results=200, region_code=rc)
            print(f"[{rc}] ditemukan {len(trend)} video")
            for item in tqdm(trend, desc=f"Memproses {rc}"):
                vid = item['id']
                process_video(youtube, vid, region_code=rc)
                time.sleep(0.7)
            time.sleep(2)
        break
def main():
    youtube = get_youtube_service(API_KEY)
    while True:
        print("\n=== YouTube Data Extractor ===")
        print("1. Ambil data dari satu video (masukkan URL)")
        print("2. Ambil data dari sebaguian video trending di dunia")
        print("3. Keluar")
        choice = input("Pilih menu (1/2/3): ").strip()
        try:
            if choice == '1':
                url = input("Masukkan URL video YouTube: ").strip()
                try:
                    video_id = extract_video_id(url)
                except ValueError as e:
                    print(f"Error: {e}")
                    continue
                print(f"Memproses video ID: {video_id}")
                process_video(youtube, video_id, region_code='MANUAL')

            elif choice == '2':
                start = direktorat(youtube)

            elif choice == '3':
                print("Keluar. Sampai jumpa!")
                break
            else:
                print("Pilihan tidak valid. Silakan pilih 1, 2, atau 3.")
        except Exception as e:
            print(f"Terjadi kesalahan: {e}")
        except KeyboardInterrup:
            print("program dibatalkan oleh user\nterimaksih sudah mencoba\n")
            break
if __name__ == '__main__':
    main()
