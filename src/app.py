from fastapi import FastAPI, Header, HTTPException, Depends
import logging
import requests
import json
from netmiko import ConnectHandler
from ncclient import manager
import getpass
import xmltodict
import importlib.metadata
from pydantic import BaseModel

app = FastAPI()
logging.basicConfig(
    filename='logs/lab6.log',
    filemode='a',
    level=logging.INFO
)

def labLOG(msg):
    logging.info(msg)  

def keyRING():
    global host, username, password, labTOKEN
    host = input("Enter the device hostname or IP address: ")
    username = input("Enter the device username: ")
    password = getpass.getpass("Enter the device password: ")
    labTOKEN = "lab6-secret-token"

def myLOCK(token: str = Header(default=None, alias="X-Webhook-Token")):
    if token != labTOKEN:
        labLOG("SECURITY_VALIDATION=FAIL")
        raise HTTPException(status_code=401, detail="Invalid Key")
    labLOG("SECURITY_VALIDATION=PASS")

@app.on_event("startup")
def startup_event():
    labLOG("LAB6_START")
    labLOG("[STEP 2] Dev Container Started")
    for package in ["fastapi", "uvicorn", "requests", "netmiko", "ncclient", "xmltodict", "pydantic"]:
        try:
            importlib.metadata.version(package)
            labLOG(f"PKG_OK: {package}")
        except importlib.metadata.PackageNotFoundError:
            labLOG(f"PKG_MISSING: {package}") 
    keyRING()
    labLOG("SERVER_STARTED")

@app.post("/joke", dependencies=[Depends(myLOCK)])
def myDADDYJOKES():
    labLOG("WEBHOOK_RECEIVED=/joke")
    labLOG("JOKE_API_CALLED")
    laughTRACK = requests.get(
        "https://icanhazdadjoke.com/",
        headers={"Accept": "application/json"},
        timeout=30
    )

    if laughTRACK.status_code != 200:
        raise HTTPException(status_code=502, detail="Failed to fetch joke")
    joke = laughTRACK.json()
    with open("data/joke.json", "w") as file:
        json.dump(joke, file, indent=4)
    with open("data/joke.txt", "w") as file:
        file.write(joke["joke"])
    labLOG("RAW_SAVED=joke.json")
    return joke

@app.post("/card/draw", dependencies=[Depends(myLOCK)])
def myHUGEDECK():
    labLOG("WEBHOOK_RECEIVED=/card/draw")
    labLOG("CARD_API_CALLED")
    deckLIST = requests.get(
        "https://deckofcardsapi.com/api/deck/new/shuffle/?deck_count=1",
        headers={"Accept": "application/json"},
        timeout=30
        )
    if deckLIST.status_code != 200:
        raise HTTPException(status_code=502, detail="Failed to create a new deck")
    aDECK = deckLIST.json()
    myDECK = aDECK.get("deck_id")
    getDECK = requests.get(f"https://deckofcardsapi.com/api/deck/{myDECK}/draw/?count=1")
    if getDECK.status_code != 200:
        raise HTTPException(status_code=502, detail="Failed to draw a card")
    topDECK = getDECK.json()
    with open("data/card.json", "w") as file:
        json.dump(topDECK, file, indent=4)
    with open("data/card.txt", "w") as file:
        for draw in topDECK["cards"]:
            file.write(f"{draw['value']} of {draw['suit']}\n")
    
    labLOG("RAW_SAVED=card.json")

    return topDECK

class CommandRequest(BaseModel):
    command: str = "show version"

@app.post("/device/command", dependencies=[Depends(myLOCK)])
def cmdPOINT(payload: CommandRequest):
    labLOG("WEBHOOK_RECEIVED=/device/command")
    labLOG("NETWORK_DEVICE_CALLED")
    device = {
        "device_type": "cisco_ios",
        "host": host,
        "username": username,
        "password": password
    }

    try:
        with ConnectHandler(**device) as net_connect:
            command = payload.command.strip() or "show version"
            output = net_connect.send_command(command)
            running_config = net_connect.send_command("show running-config")
            labLOG("CONNECT_OK: NETMIKO")
            with open("data/device_running_config.txt", "w") as file:
                file.write(running_config)
            labLOG("CONFIG_BACKUP_SAVED")
            with open("data/device_cmd.txt", "w") as file:
                file.write(output)
            labLOG("DEVICE_COMMAND_SAVED")
            return {"output": output}

    except Exception as e:
        labLOG(f"ERROR_FAILED: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to connect to the device or execute command"
        )

@app.post("/restconf/system", dependencies=[Depends(myLOCK)])
def restPOINT():
    labLOG("WEBHOOK_RECEIVED=/restconf/system")
    labLOG("RESTCONF_CALLED")
    url = f"https://{host}/restconf/data/Cisco-IOS-XE-native:native"
    headers = {
        "Accept": "application/yang-data+json",
        "Content-Type": "application/yang-data+json"
    }
    try:
        response = requests.get(
        url, headers=headers, 
        auth=(username, password), 
        verify=False,
        timeout=30
        )
        response.raise_for_status()
        restconf_data = response.json()
        with open("data/restconf_system.json", "w") as file:
            json.dump(restconf_data, file, indent=4)
        labLOG("RAW_SAVED=restconf_system.json")
        native = restconf_data.get("Cisco-IOS-XE-native:native", {})
        udi = native.get("license", {}).get("udi", {})
        summary = {
            "hostname": native.get("hostname"),
            "version": native.get("version"),
            "model": udi.get("pid")
        }
        return summary
    
    except requests.exceptions.RequestException as e:
        labLOG(f"ERROR_FAILED: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch RESTCONF data")

@app.post("/netconf/system", dependencies=[Depends(myLOCK)])
def netPOINT():
    labLOG("WEBHOOK_RECEIVED=/netconf/system")
    labLOG("NETCONF_CALLED")

    try:
        with manager.connect(
            host=host, 
            port=830, 
            username=username, 
            password=password, 
            hostkey_verify=False, 
            allow_agent=False, 
            look_for_keys=False
        ) as m:
            netconf_data = m.get_config(source="running")
            with open("data/netconf_system.xml", "w") as file:
                file.write(str(netconf_data))
            labLOG("RAW_SAVED=netconf_system.xml")
            parsed_data = xmltodict.parse(str(netconf_data))
            data = parsed_data.get("rpc-reply", {}).get("data", {})
            native = data.get("native", {})
            udi = native.get("license", {}).get("udi", {})
            summary = {
                "hostname": native.get("hostname"),
                "version": native.get("version"),
                "model": udi.get("pid")
            }
            return summary            

    except Exception as e:
        labLOG(f"ERROR_FAILED: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch NETCONF data")

@app.post("/eem/event", dependencies=[Depends(myLOCK)])
def eventPOINT(payload: dict):
    labLOG("WEBHOOK_RECEIVED=/eem/event")
    labLOG("EEM_EVENT_RECEIVED")
    labLOG(f"EEM_PAYLOAD={payload}")

    with open("data/eem_event.json", "w") as file:
        json.dump(payload, file, indent=4)

    labLOG("EEM_EVENT_SAVED")

    return {
        "message": "EEM event received successfully",
        "status": "success",
        "event": payload
    }

@app.post("/eem/configure", dependencies=[Depends(myLOCK)])
def eemCONFIG():

    commands = [
        "event manager applet L6_INTERFACE_DOWN",
        'event syslog pattern "LINK-3-UPDOWN.*changed state to down"',
        'action 1.0 syslog msg "Lab 6 interface down"'
    ]

    fallback = """
    Guestshell was unavailable in the Cisco Catalyst 8000V sandbox used for this lab.
    Another IOS XE platform may support Guestshell.
    Guestshell would allow the EEM applet to execute the HTTP POST.
    The /eem/event endpoint was tested successfully using a manual POST request.
    """

    try:
        with ConnectHandler(
            device_type="cisco_ios",
            host=host,
            username=username,
            password=password
        ) as net_connect:
            net_connect.send_config_set(commands)
            net_connect.save_config()

        with open("data/eem_config.txt", "w") as file:
            file.write("\n".join(commands) + "\n" + fallback)

        labLOG("EEM_CONFIG_SAVED")

        return {"status": "EEM configured"}

    except Exception as e:
        labLOG(f"ERROR_FAILED: {e}")
        raise HTTPException(status_code=500, detail="Failed to configure EEM")

def overALL():
    joke = json.load(open("data/joke.json", "r"))
    card = json.load(open("data/card.json", "r"))
    restconf = json.load(open("data/restconf_system.json", "r"))
    native = restconf["Cisco-IOS-XE-native:native"]
    netconf = xmltodict.parse(open("data/netconf_system.xml", "r").read())
    native_netconf = netconf["rpc-reply"]["data"]["native"]
    with open("data/device_cmd.txt", "r") as file:
        device = file.read()
    summary = f"""
    LAB 6 SUMMARY

    JOKE ENDPOINT
    {joke["joke"]}

    CARD ENDPOINT
    {card["cards"][0]["value"]} of {card["cards"][0]["suit"]}

    DEVICE COMMAND
    {device}

    RESTCONF ENDPOINT
    Hostname: {native["hostname"]}
    Version: {native["version"]}
    Model: {native["license"]["udi"]["pid"]}

    NETCONF ENDPOINT
    Hostname: {native_netconf["hostname"]}
    Version: {native_netconf["version"]}
    Model: {native_netconf["license"]["udi"]["pid"]}

    EEM APPLET:
    Interface-down applet configured.
    Guestshell unavailable in Cisco Catalyst 8000V sandbox.
    Manual webhook test successful.
    See data/eem_config.txt.
    """
    with open("data/summary.txt", "w") as file:
        file.write(summary)
    labLOG("SUMMARY_SAVED")
    labLOG("TESTING_COMPLETE")

@app.post("/summary")
def summaryPOINT(token: str = Depends(myLOCK)):
    overALL()

    with open("data/summary.txt", "r") as file:
        summary = file.read()

    return {"summary": summary}

@app.on_event("shutdown")
def shutDOWN():
    labLOG("LAB6_END")