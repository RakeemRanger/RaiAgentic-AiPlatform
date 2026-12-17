import shutil
import subprocess

def run_command(cmd: list[str]):
    executable = shutil.which(cmd[0]) or cmd[0]
    subprocess.run([executable, *cmd[1:]], check=True)