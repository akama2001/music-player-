#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Remove BOM from main.py if present and ensure UTF-8 encoding"""

# Read file as bytes
with open('main.py', 'rb') as f:
    content = f.read()

print(f"Original file size: {len(content)} bytes")

# Check for and remove UTF-8 BOM (EF BB BF)
if content.startswith(b'\xef\xbb\xbf'):
    content = content[3:]
    print("Removed UTF-8 BOM")
else:
    print("No UTF-8 BOM found")

# Check for and remove UTF-16 BOMs if present
if content.startswith(b'\xff\xfe'):
    content = content[2:]
    print("Removed UTF-16 LE BOM")
elif content.startswith(b'\xfe\xff'):
    content = content[2:]
    print("Removed UTF-16 BE BOM")

# Decode as UTF-8 to verify
try:
    text = content.decode('utf-8')
    print(f"Successfully decoded as UTF-8: {len(text)} characters")
    
    # Save without BOM
    with open('main.py', 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    
    print("File saved without BOM in UTF-8 encoding")
    
    # Show first few lines
    lines = text.split('\n')[:5]
    print("\nFirst 5 lines:")
    for i, line in enumerate(lines, 1):
        print(f"{i}: {line}")
        
except UnicodeDecodeError as e:
    print(f"Error: {e}")
    print("File may not be valid UTF-8")
