import speech_recognition as sr
import requests
import os
import serial
from time import sleep, time
import math

# -------------------------
# CONFIG
# -------------------------
API_KEY = "AIzaSyBxpHRRjf7HPl1uOukz833qAG-gG23F9OM"
MIC_INDEX = 1

# -------------------------
# GPS SETUP
# -------------------------
gps = serial.Serial("/dev/ttyAMA0", baudrate=9600, timeout=1)

# -------------------------
# SPEAK FUNCTION (FIXED)
# -------------------------
def speak(text):
    print("??", text)
    os.system(f'espeak -s 140 "{text}"')
    sleep(1)

# -------------------------
# DISTANCE FUNCTION
# -------------------------
def distance(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1-a))

# -------------------------
# GPS FUNCTION
# -------------------------
def get_location():
    gps.reset_input_buffer()
    start_time = time()

    while time() - start_time < 10:
        try:
            line = gps.readline().decode(errors='ignore')

            if "$GPRMC" in line:
                parts = line.split(",")

                if len(parts) > 6 and parts[2] == "A":
                    lat = parts[3]
                    lon = parts[5]

                    latitude = float(lat[:2]) + float(lat[2:]) / 60
                    longitude = float(lon[:3]) + float(lon[3:]) / 60

                    return latitude, longitude
        except:
            pass

    return None

# -------------------------
# CLEAN ADDRESS (SHORT)
# -------------------------
def get_address(lat, lon):
    url = "https://maps.googleapis.com/maps/api/geocode/json"

    params = {
        "latlng": f"{lat},{lon}",
        "key": API_KEY
    }

    try:
        res = requests.get(url, params=params)
        data = res.json()

        if data["status"] == "OK":
            components = data["results"][0]["address_components"]

            area = city = ""

            for comp in components:
                if "sublocality" in comp["types"]:
                    area = comp["long_name"]

                elif "locality" in comp["types"]:
                    city = comp["long_name"]

            return f"{area}, {city}" if area and city else city

        return "your current location"

    except:
        return "your current location"

# -------------------------
# VOICE INPUT (CONTINUOUS)
# -------------------------
def get_destination():
    r = sr.Recognizer()
    mic = sr.Microphone(device_index=MIC_INDEX)

    while True:
        with mic as source:
            print("?? Listening...")
            r.adjust_for_ambient_noise(source, duration=1)

            try:
                audio = r.listen(source, timeout=5, phrase_time_limit=6)

                text = r.recognize_google(audio, language="en-IN")
                print("You said:", text)
                speak(text)

                if "stop" in text.lower():
                    speak("Stopping navigation")
                    return None

                return text

            except sr.WaitTimeoutError:
                speak("Please say again")

            except sr.UnknownValueError:
                speak("I could not understand")

            except sr.RequestError:
                speak("Internet issue")
                return None

# -------------------------
# GET DIRECTIONS
# -------------------------
def get_directions(origin, destination):
    url = "https://maps.googleapis.com/maps/api/directions/json"

    params = {
        "origin": origin,
        "destination": destination,
        "mode": "walking",
        "key": API_KEY
    }

    res = requests.get(url, params=params)
    data = res.json()

    if data["status"] != "OK":
        speak("Unable to get directions")
        return None, None

    leg = data["routes"][0]["legs"][0]
    total_distance = leg["distance"]["text"]
    steps = leg["steps"]

    route = []

    for step in steps:
        instr = step["html_instructions"]
        instr = instr.replace("<b>", "").replace("</b>", "")
        instr = instr.replace("<div style=\"font-size:0.9em\">", " ")
        instr = instr.replace("</div>", "")

        route.append({
            "instruction": instr,
            "distance": step["distance"]["text"],
            "lat": step["end_location"]["lat"],
            "lng": step["end_location"]["lng"]
        })

    return route, total_distance

    # -------------------------
# OVERVIEW
# -------------------------
def speak_overview(destination, total_distance, route):
    speak(f"Destination is {destination}")
    speak(f"It is about {total_distance} away")

    turns = sum(1 for step in route if "turn" in step["instruction"].lower())
    speak(f"There are {turns} turns")

    if route:
        first = route[0]
        speak(f"Start by {first['instruction']} for {first['distance']}")

# -------------------------
# REAL NAVIGATION
# -------------------------
def navigate(route):
    speak("Navigation started")

    step_index = 0

    while step_index < len(route):
        loc = get_location()

        if loc is None:
            continue

        lat, lon = loc
        target = route[step_index]

        dist = distance(lat, lon, target["lat"], target["lng"])
        print("Distance:", int(dist))

        if dist < 20:
            speak(target["instruction"])
            step_index += 1
            sleep(2)

        sleep(1)

    speak("You have reached your destination")

# -------------------------
# MAIN LOOP (CONTINUOUS)
# -------------------------
def main():
    speak("Navigation system started")

    while True:
        loc = get_location()

        if loc is None:
            speak("GPS not ready")
            continue

        lat, lon = loc

        address = get_address(lat, lon)
        speak(f"You are at {address}")

        origin = f"{lat},{lon}"

        destination = get_destination()

        if not destination:
            continue

        route, total_distance = get_directions(origin, destination)

        if not route:
            continue

        speak_overview(destination, total_distance, route)

        navigate(route)

        speak("Navigation finished")
        sleep(2)

# -------------------------
# RUN
# -------------------------
if __name__ == "__main__":
    main()
