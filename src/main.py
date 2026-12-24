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
from prettytable import PrettyTable

path = file_path = Path(__file__).resolve().parent
os.system("clear")
user_name = getpass.getuser()

ollama = subprocess.Popen(["ollama", "serve"],stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

model_config = open(f"{path}/config/model.cfg", 'r')
model_name = model_config.readline().strip()


if model_name.startswith("model="):
    model = model_name.split("=", 1)[1].strip()

    if model == "":
    	subprocess.run(["ollama list"], shell=True)
    	enter_model = str(input("Enter model name: "))
    	file = open(f"{path}/config/model.cfg", 'w')
    	file.write(f"model={enter_model}")
    	file.close()
    	print(f"The {enter_model} is written in {path}/config/model.cfg")
    	model = enter_model
model_config.close()    	  	




with open(f"{path}/config/config.cfg", "r", encoding="utf-8") as config:
    active_flags = {
        line.strip() for line in config
        if line.strip() and not line.strip().startswith("#")
    }

config_logo = "show_logo" in active_flags
config_commands = "show_commands" in active_flags
config_logs = "show_logs" in active_flags
config_ollama_exit = "ollama_exit" in active_flags
config_clear_exit = "clear_exit" in active_flags

with open(f"{path}/config/prompt.cfg", "r", encoding="utf-8") as prompt:
    prompt = "".join(
        line for line in prompt
        if not line.strip().startswith("#")
    )

state = {
    "model": model,
    "base_url": "http://localhost:11434",
    "history": [{"role": "system", f"content": prompt}],
}


def clear(args):
    os.system("clear")
    state["history"] = [state["history"][0]]
    print("Chat and screen cleared.")
    time.sleep(1)
    os.system("clear")

def exit_chat(args):
    print("Stopping the Ollama...")
    if config_ollama_exit == True:
        ollama.terminate()
    else:
        print("Ollama was not stopped")
    time.sleep(1.5)
    print("Exit!")
    if config_clear_exit == True:
        clear(args)
        sys.exit()
    else:
        sys.exit()

def command_list(args=None):
    table = PrettyTable()
    table.field_names = ["commands", "for what"]
    table.add_rows(
        [
            ["/help", "command list"],
            ["/clear", "screen cleaning"],
            ["/save [name]", "save history in json"],
            ["/model [name]", "change model"],
            ["/file [path]", "Add file to context"],
            ["/copy", "copy in copiboard"],
            ["/status", "overall status"],
            ["/exit", "exit from program"]
        ]
    )
    print(table)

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
            print(f"{state['model']}: ", end="", flush=True)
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
    except urllib.error.HTTPError as e:
        print(f"\n[Error] {e.code}: {e.read().decode(errors='replace')}\n")
        state["history"].pop()
    except urllib.error.URLError:
        print("\n[Error] Ollama is not running. Start it with 'ollama serve'.\n")
        state["history"].pop()
    except KeyboardInterrupt:
        print("\n[Interrupted]\n")
        if full_reply:
            state["history"].append({"role": "assistant", "content": full_reply})

if config_logs == True:
    print(f"Lauch from {path}")
    time.sleep(0.5)
    print(f"Show logs:{config_logs}")
    time.sleep(0.2)
    print(f"Show commands:{config_commands}")
    time.sleep(0.2)
    print(f"Clearing the screen upon exit:{config_clear_exit}")
    time.sleep(0.2)
    print(f"Show logo:{config_logo}")
    time.sleep(0.2)
    print(f"Exit from ollama:{config_ollama_exit}")


if config_logo == True:
    print(fr"""
▄█▀▀▀█▄ ██  ██                ▄█▀▀▀█▄ ██      ▀▀██▀▀
██   ██ ██  ██  ▀█▄ ▄█▀ ▄▄▄▄▄ ██      ██        ██
██   ██ ██  ██   ▄█▀█▄  ▀▀▀▀▀ ██      ██        ██
▀█▄▄▄█▀ ▀█▄ ▀█▄ ▀▀   ▀▀       ▀█▄▄▄█▀ ██▄▄▄▄▄ ▄▄██▄▄
    """)
if config_commands == True:
	command_list()

else:
    print("For show commands - /help")


commands = {
    "/clear": clear,
    "/exit": exit_chat,
    "/help": command_list,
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
