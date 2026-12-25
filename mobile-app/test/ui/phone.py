"""Drives the installed app on the emulator.  python phone.py signup|trip"""
import subprocess, os, re, sys, time
ADB = os.path.join(os.environ["LOCALAPPDATA"], "Android/Sdk/platform-tools/adb.exe"); SH = os.path.join(os.environ.get("SHOTS", "."), ""); T0 = time.time()
def adb(*a, raw=False): r = subprocess.run([ADB, "-s", "emulator-5580", *a], capture_output=True, timeout=40).stdout; return r if raw else r.decode("utf8", "replace")
def sh(c): return adb("shell", c)
def shot(n): open(SH + n + ".png", "wb").write(adb("exec-out", "screencap", "-p", raw=True)); print(f"{time.time()-T0:4.0f}s shot", n, flush=True)
def nodes():
    sh("uiautomator dump /sdcard/u.xml"); x = sh("cat /sdcard/u.xml"); out = []
    for m in re.finditer(r"<node [^>]*>", x):
        g = lambda k: (re.search(k + r'="([^"]*)"', m[0]) or [0, ""])[1]; b = list(map(int, re.findall(r"\d+", g("bounds")))); out.append((g("text") or g("content-desc"), b, g("class")))
    return out
def tap(label, exact=True, wait=8):
    t = time.time()
    while time.time() - t < wait:
        for x, b, c in nodes():
            if (x == label if exact else label.lower() in x.lower()) and b[2] > b[0] and b[3] > b[1]: sh(f"input tap {(b[0]+b[2])//2} {(b[1]+b[3])//2}"); print(f"{time.time()-T0:4.0f}s tap", x[:50], flush=True); return True
    print("NOT FOUND", label, [n[0] for n in nodes() if n[0]][:40]); return False
def fix(la, lo, v=0): adb("emu", "geo", "fix", str(lo), str(la), "800", "10", f"{v*1.94384:.1f}")
def text(): return [n[0] for n in nodes() if n[0]]
if sys.argv[1] == "signup":
    sh("pm clear in.chinthapalli.maps"); sh("am start -W -n in.chinthapalli.maps/.MainActivity"); 
    for _ in range(30):
        f = [b for x, b, c in nodes() if c.endswith("EditText")]
        if len(f) == 4: break
        time.sleep(1)
    b = f[0]; sh(f"input tap {(b[0]+b[2])//2} {(b[1]+b[3])//2}"); time.sleep(1.2)
    for v in ["Test", "9000000001", "longenough1", "http://localhost:8787"]: sh(f"input text '{v}'"); sh("input keyevent 61"); time.sleep(.3)
    "mInputShown=true" in sh("dumpsys input_method") and sh("input keyevent 4"); time.sleep(.6); tap("Create account", wait=5) if False else None
    b = [b for x, b, c in nodes() if x == "Create account"][-1]; sh(f"input tap {(b[0]+b[2])//2} {(b[1]+b[3])//2}"); time.sleep(2.5); shot("e3"); tap("While using the app", False); time.sleep(1); fix(17.8705, 82.3518); time.sleep(2); fix(17.8705, 82.3518); time.sleep(4); shot("e4"); print(text()[:40])
if sys.argv[1] == "plan":
    sh("cmd connectivity airplane-mode enable"); time.sleep(1); tap("Where do you want to go?"); time.sleep(1); sh("input text lambasingi"); time.sleep(1.5); shot("e5"); tap("Lambasingi", False); time.sleep(1.5); fix(17.8705, 82.3518); tap("Directions"); time.sleep(3); fix(17.8705, 82.3518); shot("e6"); print(text()[-16:])
if sys.argv[1] == "drive":     # needs points.txt from points.mjs
    pts = [tuple(map(float, l.split())) for l in open(sys.argv[2])]; dark = len(sys.argv) > 3; sh("logcat -c"); fix(*pts[0]); 
    if not dark: tap("Start"); time.sleep(1); tap("Allow", wait=3)
    else: sh("input keyevent 26")
    for i, q in enumerate(pts):
        t = time.time(); fix(*q, 14)
        if not dark and i in (len(pts) // 3, len(pts) * 2 // 3, len(pts) - 1): shot(f"d{i}")
        time.sleep(max(0, 1 - (time.time() - t)))
    if dark: print("screen:", re.search(r"mWakefulness=\w+", sh("dumpsys power"))[0]); print(re.findall(r"android.(?:title|text)=String \(([^)]*)\)", sh("dumpsys notification --noredact | grep -A60 in.chinthapalli.maps"))[:4]); sh("input keyevent 26"); time.sleep(.5); sh("wm dismiss-keyguard"); time.sleep(1.5); shot("dark")
    print("service:", "NavService" in sh("dumpsys activity services in.chinthapalli.maps")); print(sh("logcat -d | grep -iE 'AndroidRuntime|FATAL|Capacitor.*rror' | tail -5"))
