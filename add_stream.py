import base64

# Base64 encoded streaming function
code_b64 = """
YXN5bmMgZGVmIF9zdHJlYW1fbW9kZWwodGFza19pZDogc3RyLCBtb2RlbF9pbmZvOiBkaWN0LCBtZXNzYWdlczogbGlzdCkgLT4gc3RyOgogICAgIiIiTGEgb3V0IGZ1bmN0aW9uIGZvciBzdHJlYW1pbmcgbW9kZWwgY2FsbHMgYW5kIHJldHVybiB0aGUgZnVsbCBjb250ZW50LiIiIgogICAgcGFzcw==
"""

print(base64.b64decode(code_b64.strip()).decode())
