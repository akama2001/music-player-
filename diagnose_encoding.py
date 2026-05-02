#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diagnose and fix encoding of main.py"""

# Read raw bytes
with open('main.py', 'rb') as f:
    raw = f.read()

# Write diagnosis to file
with open('encoding_diagnosis.txt', 'w', encoding='utf-8') as log:
    log.write(f"File size: {len(raw)} bytes\n")
    
    # Check BOM
    has_bom = raw.startswith(b'\xef\xbb\xbf')
    log.write(f"Has UTF-8 BOM: {has_bom}\n")
    
    if has_bom:
        raw_no_bom = raw[3:]
    else:
        raw_no_bom = raw
    
    log.write(f"First 100 bytes (hex): {raw_no_bom[:100].hex()}\n")
    log.write(f"First 100 bytes (repr): {repr(raw_no_bom[:100])}\n\n")
    
    # Try different decodings
    encodings_to_try = ['utf-8', 'cp1251', 'cp866', 'iso-8859-5', 'koi8-r']
    
    for enc in encodings_to_try:
        try:
            text = raw_no_bom.decode(enc)
            log.write(f"\nSuccessfully decoded as {enc}!\n")
            log.write(f"First 200 chars: {text[:200]}\n")
            break
        except Exception as e:
            log.write(f"Failed to decode as {enc}: {e}\n")
    
    # Check if it looks like double-encoded UTF-8
    # If original was UTF-8, and it was read as cp1251 and saved as UTF-8
    # Then reading as UTF-8 gives us garbled text
    # To fix: encode garbled as cp1251, then decode as UTF-8
    
    log.write("\n\n--- Trying to fix double-encoding ---\n")
    try:
        garbled = raw_no_bom.decode('utf-8')
        log.write("Read as UTF-8 successfully\n")
        
        # Try to encode garbled text as cp1251 to get original bytes
        original_bytes = bytearray()
        failed = 0
        for char in garbled:
            try:
                b = char.encode('cp1251')
                if len(b) == 1:
                    original_bytes.append(b[0])
            except:
                failed += 1
                pass
        
        log.write(f"Converted {len(original_bytes)} bytes, failed on {failed} chars\n")
        
        # Try to decode original bytes as UTF-8
        try:
            fixed_text = original_bytes.decode('utf-8')
            log.write("SUCCESS! Fixed text decoded as UTF-8\n")
            log.write(f"First 300 chars:\n{fixed_text[:300]}\n")
            
            # Save the fixed file
            with open('main.py', 'w', encoding='utf-8-sig') as f:
                f.write(fixed_text)
            log.write("\n*** File saved with correct encoding! ***\n")
            
        except Exception as e2:
            log.write(f"Failed to decode as UTF-8: {e2}\n")
            
    except Exception as e:
        log.write(f"Error: {e}\n")

log.write("\nDone! Check encoding_diagnosis.txt for results.\n")
