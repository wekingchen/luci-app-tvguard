#!/usr/bin/env python3
"""Use real authenticated LuCI in an isolated OpenWrt guest. No router credentials
or pairing key are captured. The only password is a disposable VM fixture."""
import json
import os
import shutil
import subprocess
import sys
from urllib.request import Request, urlopen
from selenium.common.exceptions import TimeoutException
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

lan, bound = sys.argv[1:]
base = "http://" + lan
payload={"jsonrpc":"2.0","id":1,"method":"call","params":[
    "0"*32,"file","exec",{"command":"/usr/libexec/tvguard-agent-pair-manage","params":["open"]}]}
req=Request(base+"/ubus",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
with urlopen(req,timeout=10) as resp:
    msg=json.load(resp)
assert msg.get("result",[None])[0] == 6 or msg.get("error",{}).get("code") == -32002, "anonymous write not denied by rpcd"

opts=webdriver.ChromeOptions()
opts.binary_location=shutil.which("google-chrome") or shutil.which("chromium")
for a in ("--headless=new","--no-sandbox","--disable-dev-shm-usage","--ignore-certificate-errors","--no-proxy-server","--lang=zh-CN"):
    opts.add_argument(a)
driver=webdriver.Chrome(service=Service(executable_path=shutil.which("chromedriver")),options=opts)
wait=WebDriverWait(driver,35); find=lambda s: driver.find_element(By.CSS_SELECTOR,s)
def button(title): return driver.find_element(By.XPATH,"//*[@data-tvg-agent-pair]//button[normalize-space()='"+title+"']")
def status(): return find("[data-tvg-pair-state]").text
def waitfor(s):
    try:
        wait.until(lambda d:s in status())
    except TimeoutException as e:
        # Record only the known state/hint categories, never HTML/RPC bodies.
        state=status()
        text=find("[data-tvg-agent-pair] .tvg-binding-note").text
        phase=next((x for x in ("已关闭","已开启","暂不可用","未能确认","正在检查") if x in state),"unknown")
        reason=next((x for x in ("唤醒电视","持久存储","配对凭据","Web 服务","账号无","已绑定电视") if x in text),"unknown")
        raise AssertionError(f"pair UI expected {s}, observed phase={phase}, hint={reason}") from e
def open_window(accept=True):
    b=button("开启 120 秒配对窗口");wait.until(lambda d:b.is_enabled());b.click()
    dlg=wait.until(EC.alert_is_present())
    assert bound in dlg.text
    if accept: dlg.accept();waitfor("剩余")
    else: dlg.dismiss();waitfor("已关闭")
def tvrequest(from_tv):
    # Deliberately discard the one-use test response body (contains a key).
    cmd=(["ip","netns","exec","tvgvmns"] if from_tv else [])+[
        "curl","--noproxy","*","-sS","-o","/dev/null","-w","%{http_code}","--max-time","5",
        "-H","Content-Type: text/plain","--data-binary","PAIR1\n",base+"/cgi-bin/tvguard-agent"]
    return subprocess.check_output(cmd,text=True)
try:
    driver.get(base+"/cgi-bin/luci/admin/services/tvguard/settings")
    # Bootstrap stages the login form in a hidden <section>, then LuCI moves
    # it into a modal asynchronously. Interact only with the visible controls.
    def visible(selector):
        return next((e for e in driver.find_elements(By.CSS_SELECTOR,selector)
                     if e.is_displayed() and e.is_enabled()),False)
    pwd=wait.until(lambda d:visible("input[name=luci_password]"))
    name=wait.until(lambda d:visible("input[name=luci_username]"))
    name.clear(); name.send_keys("root")
    pwd.send_keys(os.environ["TVG_TEST_VM_PASSWORD"])
    wait.until(lambda d:visible(".modal button.cbi-button-positive, form input[type=submit]")).click()
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR,"[data-tvg-agent-pair]")))
    wait.until(lambda d:"正在检查" not in status() and button("刷新状态").is_enabled())
    # Exercise the visible, read-only refresh after the bound TV is awake.
    subprocess.run(["ip","netns","exec","tvgvmns","ping","-c","1","-W","2",lan],check=True)
    button("刷新状态").click()
    waitfor("已关闭")
    open_window(False)
    assert tvrequest(True)=="403", "cancelled window allowed a TV"
    open_window()
    assert not button("开启 120 秒配对窗口").is_enabled()
    button("关闭窗口").click();waitfor("已关闭")
    assert tvrequest(True)=="403", "closed window allowed a TV"
    open_window()
    assert tvrequest(False)=="403", "unbound machine accepted"
    assert tvrequest(True)=="200", "bound television not accepted"
    assert tvrequest(True)=="403", "one-shot window not consumed"
    waitfor("已关闭")
    print("PASS: real LuCI auth, cancel / open / close, countdown, bound-only one-use pairing & auto refresh")
finally:
    driver.quit()
