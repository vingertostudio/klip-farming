import os
import json
import subprocess
from faster_whisper import WhisperModel
from google import genai

# 1. Ayarlar
VIDEO_URL = os.environ.get("VIDEO_URL", "https://www.youtube.com/watch?v=ORNEK_VIDEO_ID")
INDIRILEN_VIDEO = "kaynak_video.mp4"
CIKTI_KLASORU = "cikti_klipler"
os.makedirs(CIKTI_KLASORU, exist_ok=True)

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

def video_indir(url, cikti):
    print("Video indiriliyor...")
    cmd = [
        "yt-dlp",
        "--remote-components", "ejs:github",
        "--extractor-args", "youtube:player_client=android,web",
        "-f", "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "-o", cikti,
    ]
    if os.path.exists("cookies.txt"):
        cmd.extend(["--cookies", "cookies.txt"])
    cmd.append(url)
    subprocess.run(cmd, check=True)

def transkript_cikar(video_yolu):
    print("Whisper ile transkript çıkarılıyor...")
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(video_yolu, language="tr")

    metin_bloklari = []
    for s in segments:
        metin_bloklari.append(f"[{s.start:.1f}s - {s.end:.1f}s] {s.text.strip()}")
    return "\n".join(metin_bloklari)

def gemini_ile_an_sec(transkript):
    print("Gemini viral anları seçiyor...")
    prompt = f"""
    Sen profesyonel bir TikTok/Reels/Shorts editörüsün. Aşağıdaki yayın transkriptini incele.
    İzleyiciyi ilk 3 saniyede yakalayacak, komik, tartışmalı, yüksek enerjili veya merak uyandırıcı
    en iyi 3 klibi (her biri 30-60 saniye arası) seç.

    Sadece aşağıdaki JSON formatında yanıt ver, başka hiçbir açıklama veya markdown etiketi yazma:
    [
      {{
        "baslangic": 120.5,
        "bitis": 165.0,
        "baslik": "Klip için dikkat çekici başlık",
        "etiketler": "#yayin #kesit #komik"
      }}
    ]

    TRANSKRİPT:
    {transkript}
    """

    yanit = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    ham_yanit = yanit.text.strip()
    if ham_yanit.startswith("```"):
        ham_yanit = ham_yanit.strip("`").replace("json", "", 1).strip()
    return json.loads(ham_yanit)

def klipleri_kes(video_yolu, klipler):
    for i, klip in enumerate(klipler, 1):
        cikti_dosyasi = os.path.join(CIKTI_KLASORU, f"klip_{i}.mp4")
        sure = klip["bitis"] - klip["baslangic"]

        # 16:9 videoyu ortadan kırparak 9:16 dikey formata getirir
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(klip["baslangic"]),
            "-i", video_yolu,
            "-t", str(sure),
            "-vf", "crop=ih*9/16:ih",
            "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac",
            cikti_dosyasi
        ]
        subprocess.run(cmd, check=True)
        print(f"Hazır: {cikti_dosyasi} | {klip['baslik']}")

if __name__ == "__main__":
    video_indir(VIDEO_URL, INDIRILEN_VIDEO)
    transkript = transkript_cikar(INDIRILEN_VIDEO)
    secilen_klipler = gemini_ile_an_sec(transkript)

    with open(os.path.join(CIKTI_KLASORU, "rapor.json"), "w", encoding="utf-8") as f:
        json.dump(secilen_klipler, f, ensure_ascii=False, indent=2)

    klipleri_kes(INDIRILEN_VIDEO, secilen_klipler)
    print("Gece mesaisi tamamlandı!")
