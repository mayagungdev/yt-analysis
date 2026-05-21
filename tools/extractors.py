import re
from datetime import datetime, timedelta
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import pytz

WIB = pytz.timezone('Asia/Jakarta')

def get_youtube_service(api_key):
    """Bangun service object YouTube Data API v3."""
    return build('youtube', 'v3', developerKey=api_key)

def extract_video_id(url):
    """Ekstrak video ID dari berbagai format URL YouTube."""
    patterns = [
        r'(?:v=|/v/|youtu\.be/|/embed/|/shorts/)([0-9A-Za-z_-]{11})',
        r'^([0-9A-Za-z_-]{11})$'
    ]
    for pat in patterns:
        match = re.search(pat, url)
        if match:
            return match.group(1)
    raise ValueError("Tidak dapat mengekstrak video ID dari URL.")

def get_trending_videos(youtube, max_results=200, region_code='id'):
    """Ambil daftar video trending Indonesia."""
    videos = []
    next_page_token = None
    while len(videos) < max_results:
        request = youtube.videos().list(
            part='snippet,statistics',
            chart='mostPopular',
            regionCode=region_code,
            maxResults=min(50, max_results - len(videos)),
            pageToken=next_page_token
        )
        response = request.execute()

        items = response.get('items',[])
        videos.extend(items)

        next_page_token = response.get('nextPageToken')
        if not next_page_token:
            break
    return videos[:max_results]

def get_video_details(youtube, video_id):
    """
    Ambil detail video: snippet + statistics.
    Kembalikan dict yang sudah diolah atau None jika gagal.
    """
    try:
        request = youtube.videos().list(
            part='snippet,statistics',
            id=video_id
        )
        response = request.execute()
        items = response.get('items', [])
        if not items:
            return None
        item = items[0]
        snippet = item['snippet']
        stats = item['statistics']
        published_utc = datetime.strptime(
            snippet['publishedAt'], '%Y-%m-%dT%H:%M:%SZ'
        ).replace(tzinfo=pytz.utc)
        published_wib = published_utc.astimezone(WIB)

        return {
            'video_id': video_id,
            'channel_title': snippet.get('channelTitle', 'Unknown'),
            'title': snippet.get('title', 'Tanpa Judul'),
            'published_at_wib': published_wib.strftime('%Y-%m-%d-%H:%M:%S'),
            'likes': int(stats.get('likeCount', 0)),
            'views': int(stats.get('viewCount', 0)),
            'comment_count': int(stats.get('commentCount', 0))
        }
    except HttpError as e:
        print(f"  [!] Gagal mengambil detail video {video_id}: {e}")
        return None

def fetch_all_comments(youtube, video_id, max_comments):
    """
    Ambil komentar paling atas (thread) maksimal max_comments.
    Urutan: relevance (default).
    Mengembalikan list dict komentar.
    """
    comments = []
    next_page_token = None
    while True:
        try:
            request = youtube.commentThreads().list(
                part='snippet',
                videoId=video_id,
                maxResults=min(100, max_comments - len(comments)),
                pageToken=next_page_token,
                order='relevance',
                textFormat='plainText'
            )
            response = request.execute()
        except HttpError as e:
            print(f"    [!] Error mengambil komentar: {e}")
            break

        for item in response.get('items', []):
            snippet = item['snippet']['topLevelComment']['snippet']
            pub_utc = datetime.strptime(
                snippet['publishedAt'], '%Y-%m-%dT%H:%M:%SZ'
            ).replace(tzinfo=pytz.utc)
            pub_wib = pub_utc.astimezone(WIB)

            comments.append({
                'username': snippet.get('authorDisplayName', 'Anonim'),
                'comment': snippet.get('textDisplay', '').replace('\n', ' '),
                'like_count': snippet.get('likeCount', 0),
                'reply_count': item['snippet'].get('totalReplyCount', 0),
                'published_at_wib': pub_wib.strftime('%Y-%m-%d-%H:%M:%S')
            })
            if len(comments) >= max_comments:
                break

        next_page_token = response.get('nextPageToken')
        if not next_page_token or len(comments) >= max_comments:
            break
    return comments

def get_comments_for_video(youtube, video_id, comment_count):
    """
    Tentukan strategi pengambilan komentar:
    - Jika <= 300, ambil semua komentar (tanpa reply detail).
    - Jika > 300, ambil 200 komentar teratas.
    Mengembalikan list komentar.
    """
    if comment_count == 0:
        return []
    if comment_count <= 500:
        max_comments = comment_count  # ambil semua
        print(f"    Komentar ≤ 500, mengambil semua ({comment_count})")
    else:
        max_comments = 500  # batas 200 teratas
        print(f"    Komentar > 500, mengambil 500 teratas")
    return fetch_all_comments(youtube, video_id, max_comments)
