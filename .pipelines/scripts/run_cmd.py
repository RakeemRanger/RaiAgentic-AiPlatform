import subprocess

def run_command(cmd: list[str]):
    try:
        results = subprocess.run(cmd, capture_output=True)
        if results.returncode != 0:
            return 1, results.stderr
        return print(results.stdout)
    except Exception as e:
        return 1, e