# =========================
# IMPORTS
# =========================
from gpiozero import DistanceSensor, Buzzer, Button
import speech_recognition as sr
import requests
import serial
import RPi.GPIO as GPIO
from time import sleep, time
from datetime import datetime
import math
import os

# =========================
# CONFIG
# =========================
BOT_TOKEN = "8682243538:AAHCyVgim4EDg-99X0Yt_vCMhsRGEiVciSc"
CHAT_ID = "1721703697"
API_KEY = "AIzaSyBxpHRRjf7HPl1uOukz833qAG-gG23F9OM"
MIC_INDEX = 1

# =========================
# HARDWARE
# =========================
front = DistanceSensor(echo=24, trigger=23)
left = DistanceSensor(echo=27, trigger=17)
right = DistanceSensor(echo=6, trigger=5)

buzzer = Buzzer(18)

emergency_button = Button(22)
NAV_BUTTON_PIN = 4

GPIO.setmode(GPIO.BCM)
GPIO.setup(NAV_BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)

gps = serial.Serial("/dev/ttyAMA0", baudrate=9600, timeout=1)

# =========================
# GLOBALS
# =========================
last_message = ""
last_speak_time = 0

# =========================
# SPEAK FUNCTION (SMART)
# =========================
def speak(text):
    global last_speak_time

    if time() - last_speak_time < 1.5:
        return

    print("??", text)

    os.system("pkill espeak")
    os.system(f'espeak -s 135 "{text}" >/dev/null 2>&1 &')

    last_speak_time = time()

# =========================
# TELEGRAM
# =========================
def send_telegram(link):
    try:
        current_time = datetime.now().strftime("%H:%M:%S")

        message = (
            "?? EMERGENCY ALERT ??\n"
            "?? Immediate assistance required.\n\n"
            f"?? Location:\n{link}\n\n"
            f"? Time: {current_time}"
        )

        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

        requests.post(url, data={
            "chat_id": CHAT_ID,
            "text": message
        })

        print("Telegram sent")

    except Exception as e:
        print("Telegram error:", e)

# =========================
# BUZZER
# =========================
def buzzer_control(distance):
    if distance < 20:
        buzzer.on()
    elif distance < 50:
        buzzer.beep(on_time=0.1, off_time=0.1, n=1, background=True)
    elif distance < 100:
        buzzer.beep(on_time=0.3, off_time=0.3, n=1, background=True)
    else:
        buzzer.off()

# =========================
# GPS
# =========================
def get_location():
    start = time()

    while time() - start < 2:
        try:
            line = gps.readline().decode(errors='ignore')

            if "$GPRMC" in line:
                parts = line.split(",")

                if parts[2] == "A":
                    lat = float(parts[3][:2]) + float(parts[3][2:]) / 60
                    lon = float(parts[5][:3]) + float(parts[5][3:]) / 60
                    return lat, lon
        except:
            pass

    return None, None


# =========================
# DISTANCE CALC
# =========================
def distance_calc(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1-a))

# =========================
# VOICE INPUT
# =========================
def get_destination():
    r = sr.Recognizer()
    mic = sr.Microphone(device_index=MIC_INDEX)

    while True:
        with mic as source:
            speak("Please tell me your destination")

            r.adjust_for_ambient_noise(source, duration=1)

            try:
                audio = r.listen(source, timeout=5, phrase_time_limit=6)

                text = r.recognize_google(audio, language="en-IN")
                print("You said:", text)

                speak(f"You said {text}")

                if "mit" in text.lower():
                    return "MIT Academy of Engineering Pune"

                return text + ", Pune"

            except:
                speak("I did not catch that. Please repeat")

# =========================
# DIRECTIONS
# =========================
def get_directions(origin, destination):
    url = "https://maps.googleapis.com/maps/api/directions/json"

    params = {
        "origin": origin,
        "destination": destination,
        "mode": "walking",
        "key": API_KEY
    }

    data = requests.get(url, params=params).json()

    if data["status"] != "OK":
        return None, None

    leg = data["routes"][0]["legs"][0]

    route = []
    for step in leg["steps"]:
        route.append({
            "instruction": step["html_instructions"],
            "lat": step["end_location"]["lat"],
            "lng": step["end_location"]["lng"]
        })

    return route, leg["distance"]["text"]

# =========================
# NAVIGATION
# =========================
def navigate():
    speak("Navigation mode activated")

    lat, lon = get_location()

    if lat is None:
        speak("GPS signal is weak. Please wait")
        return

    destination = get_destination()
    origin = f"{lat},{lon}"

    route, dist = get_directions(origin, destination)

    if not route:
        speak("Unable to find route")
        return

    speak(f"Your destination is approximately {dist} away. Let's begin")

    i = 0
    while i < len(route):
        loc = get_location()

        if loc[0] is None:
            continue

        d = distance_calc(loc[0], loc[1], route[i]["lat"], route[i]["lng"])

        if d < 40:
            speak(route[i]["instruction"])
            i += 1

        sleep(1)

    speak("You have arrived at your destination")

    # =========================
# START MESSAGE
# =========================
print("SMART SYSTEM STARTED")
speak("System initialized. All sensors are active. You are ready to move.")

# =========================
# MAIN LOOP
# =========================
try:
    while True:

        try:
            f = front.distance * 100
            l = left.distance * 100
            r = right.distance * 100
        except:
            continue

        message = ""

        if f < 20:
            message = f"Stop immediately. Obstacle ahead at {int(f)} centimeters"
            buzzer_control(f)

        elif f < 50:
            message = f"Obstacle ahead at {int(f)} centimeters"
            buzzer_control(f)

        else:
            buzzer.off()

            if l < 50 and r < 50:
                message = f"Obstacles on both sides. Adjust carefully"

            elif l < 50:
                message = f"Obstacle on left at {int(l)} centimeters. Move slightly right"

            elif r < 50:
                message = f"Obstacle on right at {int(r)} centimeters. Move slightly left"

            else:
                message = "Path is clear. Continue walking"

        if message != last_message:
            speak(message)
            last_message = message

        # EMERGENCY BUTTON
        if emergency_button.is_pressed:
            speak("Emergency alert activated")

            lat, lon = get_location()

            if lat is None:
                send_telegram("GPS not ready")
            else:
                link = f"https://www.google.com/maps?q={lat},{lon}"
                send_telegram(link)

            sleep(5)

        # NAVIGATION BUTTON
        if GPIO.input(NAV_BUTTON_PIN) == 0:
            sleep(0.5)
            navigate()

        sleep(0.3)

except KeyboardInterrupt:
    print("Stopped")
    buzzer.off()
    os.system("pkill espeak")