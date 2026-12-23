import json
import shlex
from pathlib import Path
import urllib.request
import urllib.error
import sys
import os
import time
import getpass
import pyperclip
import subprocess
import getpass
from prettytable import PrettyTable

path = file_path = Path(__file__).resolve().parent
os.system("clear")
print(f"launch from {path}")
user_name = getpass.getuser()

model_config = open(f"{path}/model.cfg", 'r')
model_name = model_config.readline().strip()


if model_name.startswith("model="):
    model = model_name.split("=", 1)[1].strip()
    
    if model == "":
    	subprocess.run(["ollama list"], shell=True)
    	enter_model = str(input("Enter model name: "))
    	file = open(f"{path}/model.cfg", 'w')
    	file.write(f"model={enter_model}")
    	file.close()
    	print(f"The {enter_model} is written in {path}/model.txt")
model_config.close()    	  	

ollama = subprocess.Popen(["ollama", "serve"],stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


with open(f"{path}/config.cfg", "r", encoding="utf-8") as config:
    lines = config.readlines()
    active_flags = {
        line.strip() for line in config
        if line.strip() and not line.strip().startswith("#")
    }

config_logo = any("show_logo" in line for line in lines)
config_commands = any("show_commands" in line for line in lines)
config_logs = any("show_logs" in line for line in lines)
config_ollama_exit = any("ollama_exit" in line for line in lines)


if config_logs == True:
    print(f"Show logs:{config_logs}")
    print(f"Show commands:{config_commands}")
    print(f"Show logo:{config_logo}")
    print(f"Exit from ollama:{config_ollama_exit}")


if config_logo == True:
    GREEN = "\033[32m"
    RESET = "\033[30m"
    print(fr"""
▄█▀▀▀█▄ ██  ██                ▄█▀▀▀█▄ ██      ▀▀██▀▀
██   ██ ██  ██  ▀█▄ ▄█▀ ▄▄▄▄▄ ██      ██        ██
██   ██ ██  ██   ▄█▀█▄  ▀▀▀▀▀ ██      ██        ██
▀█▄▄▄█▀ ▀█▄ ▀█▄ ▀▀   ▀▀       ▀█▄▄▄█▀ ██▄▄▄▄▄ ▄▄██▄▄
    """)
if config_commands == True:
    table = PrettyTable()
    table.field_names = ["commands", "for what"]
    table.add_rows(
        [
            ["/help", "command list"],
            ["/clear", "screen cleaning"],
            ["/auth", "authification"],
            ["/auth_status", "authentication status"],
            ["/save [name]", "save history in json"],
            ["/model [name]", "change model"],
            ["/file [path]", "Add file to context"],
            ["copy", "copy in copiboard"],
            ["status", "overall status"],
            ["/exit", "exit from program"]
        ]
    )
    print(table)
    
else:
    print("For show commands - /help")    
state = {
    "model": model,
    "api_key": os.getenv("OPENAI_API_KEY", "ollama"),
    "base_url": "http://localhost:11434",  
    "history": [{"role": "system", "content": "Ты полезный CLI-ассистент."}],
}

def clear(args):
    os.system("cls" if os.name == "nt" else "clear")
    state["history"] = [state["history"][0]]
    print("Chat and screen cleared.")


def exit_chat(args):
    print("Stopping the Ollama...")
    if config_ollama_exit == True:
        res = subprocess.run(["sudo", "service", "ollama", "stop"], capture_output=True)
        if res.returncode != 0:
            subprocess.run(["sudo", "pkill", "-f", "ollama"], capture_output=True)
    else:
        print("Ollama was not stopped")
    time.sleep(1.5)
    print("Exit!")
    sys.exit()

def auth(args):
    key = getpass.getpass("Enter API key (hidden): ").strip()
    if key:
        state["api_key"] = key
        print("API key updated for current session.")
    else:
        print("Cancelled.")

def command_list(args):
    print(rf""" commands:
    /help
    /clear
    /auth
    /auth_status
    /save [name]
    /model [name]
    /file [path]
    /copy
    /status
    /exit
    """)

def auth_status(args):
    key = state["api_key"]
    if key == "ollama":
        print(f"Auth: Local mode (no key needed) -> {state['base_url']}")
    else:
        masked = f"{key[:4]}...{key[-4:]}" if len(key) > 8 else "***"
        print(f"Auth: Key set ({masked}) -> {state['base_url']}")


def save_chat(args):
    filename = args[0] if args else "chat_history.json"
    Path(filename).write_text(
        json.dumps(state["history"], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Saved to {filename}")


def change_model(args):
    if not args:
        print(f"Current model: {state['model']}")
        try:
            url = f"{state['base_url']}/api/tags"
            with urllib.request.urlopen(url, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                print("Available models:")
                for m in data.get("models", []):
                    print(f"  - {m['name']}")
        except Exception:
            print("Server offline: cannot fetch model list.")
        return

    state["model"] = args[0]
    print(f"Model switched to: {state['model']}")


def add_file(args):
    if not args:
        print("Usage: /file <path>")
        return
    path = Path(args[0])
    if not path.is_file():
        print(f"File not found: {path}")
        return
    content = path.read_text(encoding="utf-8", errors="replace")
    state["history"].append({
        "role": "user",
        "content": f"File `{path.name}`:\n```\n{content}\n```",
    })
    print(f"File '{path.name}' added to context ({len(content)} chars).")


def copy_last(args):
    for msg in reversed(state["history"]):
        if msg["role"] == "assistant":
            pyperclip.copy(msg["content"])
            print("Last AI response copied to clipboard.")
            return
    print("No AI responses yet.")


def status(args):
    msg_count = len(state["history"]) - 1
    print(f"Model: {state['model']} | Messages: {msg_count} | URL: {state['base_url']}")


def ask_ai(prompt: str):
    state["history"].append({"role": "user", "content": prompt})
    full_reply = ""

    payload = json.dumps({
        "model": state["model"],
        "messages": state["history"],
        "stream": True,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{state['base_url']}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req) as resp:
            print(f"{model}: ", end="", flush=True)
            for line in resp:
                if not line:
                    continue
                chunk = json.loads(line.decode("utf-8"))
                delta = chunk.get("message", {}).get("content", "")
                if delta:
                    print(delta, end="", flush=True)
                    full_reply += delta
                if chunk.get("done"):
                    break
            print("\n")
            state["history"].append({"role": "assistant", "content": full_reply})

    except urllib.error.URLError:
        print("\n[Error] Ollama is not running. Start it with 'ollama serve'.\n")
        state["history"].pop()
    except KeyboardInterrupt:
        print("\n[Interrupted]\n")
        if full_reply:
            state["history"].append({"role": "assistant", "content": full_reply})


commands = {
    "/clear": clear,
    "/exit": exit_chat,
    "/help": command_list,
    "/auth": auth,
    "/auth_status": auth_status,
    "/save": save_chat,
    "/model": change_model,
    "/file": add_file,
    "/copy": copy_last,
    "/status": status,
}



while True:
    try:
        user_input = input(f"{user_name}: ").strip()
        if not user_input:
            continue

        if user_input.startswith("/"):
            try:
                parts = shlex.split(user_input)
            except ValueError as e:
                print(f"Syntax error: {e}")
                continue

            cmd = parts[0].lower()
            args = parts[1:]

            action = commands.get(cmd)
            if action:
                action(args)
            else:
                print("Command not found. Type /help")
        else:
            ask_ai(user_input)

    except (KeyboardInterrupt, EOFError):
        exit_chat([])

