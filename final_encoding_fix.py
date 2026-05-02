#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fix double-encoded UTF-8 Cyrillic text in main.py"""

# Read the garbled file as UTF-8
with open('main.py', 'r', encoding='utf-8') as f:
    garbled = f.read()

print(f"Read {len(garbled)} characters")

# The garbled text was created by:
# 1. Taking original UTF-8 bytes
# 2. Decoding them as if they were cp1251 (producing garbled Unicode text)
# 3. Encoding that text as UTF-8 and saving

# To fix:
# 1. Take each character from garbled text
# 2. Find what cp1251 byte would produce that Unicode character
# 3. Collect those bytes
# 4. Decode the bytes as UTF-8

# cp1251 decoding table (what Unicode character does each cp1251 byte produce?)
cp1251_bytes = bytes(range(256))
cp1251_decoded = cp1251_bytes.decode('cp1251', errors='replace')

# Build reverse mapping: Unicode code point -> cp1251 byte
unicode_to_cp1251 = {}
for i in range(256):
    char = cp1251_decoded[i]
    if char != '\ufffd':  # Skip undefined
        unicode_to_cp1251[ord(char)] = i

# Convert garbled text back to original UTF-8 bytes
original_bytes = bytearray()
converted = 0
skipped = 0

for char in garbled:
    code_point = ord(char)
    
    if code_point in unicode_to_cp1251:
        # This character came from a cp1251 byte
        original_bytes.append(unicode_to_cp1251[code_point])
        converted += 1
    else:
        # ASCII or BOM or other
        if code_point < 128:
            original_bytes.append(code_point)
        else:
            # Unknown - skip
            skipped += 1

print(f"Converted: {converted} chars, Skipped: {skipped} chars")
print(f"Total bytes: {len(original_bytes)}")

# Decode as UTF-8
try:
    correct_text = original_bytes.decode('utf-8')
    print("Successfully decoded as UTF-8!")
except UnicodeDecodeError as e:
    print(f"UTF-8 decode error at position {e.start}: {e}")
    # Show context
    pos = e.start
    print(f"Context around error: {original_bytes[max(0,pos-20):pos+20].hex()}")
    correct_text = original_bytes.decode('utf-8', errors='replace')
    print("Decoded with replacements")

# Clean up extra blank lines that might have been introduced
lines = correct_text.split('\n')
cleaned_lines = []
for line in lines:
    cleaned_lines.append(line)
correct_text = '\n'.join(cleaned_lines)

# Write back as UTF-8 with BOM
with open('main.py', 'w', encoding='utf-8-sig') as f:
    f.write(correct_text)

print("\nFile saved with correct encoding!")

# Verify
with open('main.py', 'r', encoding='utf-8-sig') as f:
    content = f.read()
    
print(f"Final file length: {len(content)} characters")
print("\nFirst 15 lines:")
for i, line in enumerate(content.split('\n')[:15]):
    print(f"{i+1}: {line}")
