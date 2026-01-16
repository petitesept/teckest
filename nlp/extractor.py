#!/usr/bin/env python3
"""
Extractor for prescriptions from classical Chinese medical texts.
Parses text to extract prescription names, ingredients, and preparation methods.
"""

import sys
import argparse
from typing import List, Dict, Optional


def parse_prescription(text: str) -> List[Dict]:
    """
    Parse prescriptions from classical Chinese text.
    
    Args:
        text: Input text containing prescriptions
        
    Returns:
        List of prescription dictionaries
    """
    prescriptions = []
    lines = text.split('\n')
    
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        
        # Look for prescription pattern: something followed by 方
        if '方' in line and ('汤' in line or '丸' in line or '散' in line or '膏' in line or '丹' in line or '煎' in line):
            # Extract prescription name (usually ends with 方)
            name_match = None
            for keyword in ['汤', '丸', '散', '膏', '丹', '煎']:
                pos = line.find(keyword + '方')
                if pos != -1:
                    name_match = line[:pos + len(keyword)]
                    break
            
            if name_match:
                # Find ingredients and preparation
                ingredients = []
                preparation = ""
                
                # Look for ingredients in the next few lines
                j = i + 1
                found_right = False
                
                # First look for ingredients that might appear immediately after 方
                while j < len(lines) and j < i + 20:  # Look ahead max 20 lines
                    ingredient_line = lines[j].strip()
                    
                    # If we encounter '右X味' pattern, parse ingredients after it
                    if '右' in ingredient_line and '味' in ingredient_line:
                        # Then parse ingredients after '右X味'
                        j += 1  # Move to the line after '右X味'
                        
                        # Look for ingredients in the lines after '右X味' until we hit preparation instructions
                        while j < len(lines):
                            post_right_line = lines[j].strip()
                            
                            # Stop if we reach the next prescription
                            if '方' in post_right_line and any(k in post_right_line for k in ['汤', '丸', '散', '膏', '丹', '煎']):
                                break
                                
                            # Stop if we encounter preparation instructions
                            if '以水' in post_right_line or '煮' in post_right_line or '去滓' in post_right_line or '服' in post_right_line or '温服' in post_right_line:
                                # This is preparation instructions, save it for later
                                prep_lines = []
                                while j < len(lines):
                                    prep_line = lines[j].strip()
                                    if '方' in prep_line and any(k in prep_line for k in ['汤', '丸', '散', '膏', '丹', '煎']):
                                        break
                                    prep_lines.append(prep_line)
                                    j += 1
                                preparation = ' '.join(prep_lines)
                                break
                            
                            # Otherwise, parse as ingredients
                            if post_right_line and not post_right_line.startswith('右'):
                                ingredients.extend(parse_ingredients_from_line(post_right_line))
                            
                            j += 1
                        found_right = True
                        break
                    else:
                        # If this is not a '右X味' line, try to parse ingredients directly
                        if ingredient_line and not ingredient_line.startswith('右'):
                            # Only add ingredients if it's not an empty line
                            ingredients.extend(parse_ingredients_from_line(ingredient_line))
                        
                        j += 1
                
                # If no '右X味' was found, look for preparation instructions after ingredients
                if not found_right:
                    # Search for preparation instructions starting keywords
                    k = i + 1
                    while k < len(lines) and k < i + 20:
                        check_line = lines[k].strip()
                        if '以水' in check_line or '煮' in check_line or '去滓' in check_line or '服' in check_line or '温服' in check_line:
                            # Found preparation instructions, collect them
                            prep_lines = []
                            while k < len(lines):
                                prep_line = lines[k].strip()
                                if '方' in prep_line and any(p in prep_line for p in ['汤', '丸', '散', '膏', '丹', '煎']):
                                    break
                                prep_lines.append(prep_line)
                                k += 1
                            preparation = ' '.join(prep_lines)
                            break
                        k += 1
                
                # Add the prescription to the list
                prescription = {
                    "name": name_match,
                    "ingredients": ingredients,
                    "preparation": preparation,
                    "dosage": None  # We don't have specific dosage info in this format
                }
                
                prescriptions.append(prescription)
        
        i += 1
    
    return prescriptions


def parse_ingredients_from_line(line: str) -> List[Dict]:
    """
    Parse ingredients from a single line of text.
    
    Args:
        line: Line containing ingredient information
        
    Returns:
        List of ingredient dictionaries
    """
    ingredients = []
    
    # A simple approach to find herb name + quantity + notes patterns
    # This approach uses a greedy matching strategy
    
    # Define quantity units
    quantity_units = ["两", "钱", "分", "升", "合", "铢", "枚", "斤", "石"]
    
    # Find all quantity positions in the line
    import re
    
    # Find all quantity matches
    matches = []
    for unit in quantity_units:
        # Find positions where unit appears
        pos = 0
        while pos < len(line):
            unit_pos = line.find(unit, pos)
            if unit_pos == -1:
                break
            
            # Look backwards for the number part
            num_start = unit_pos
            while num_start > 0 and (line[num_start-1].isdigit() or line[num_start-1] in "一二三四五六七八九十百千万零壹贰叁肆伍陆柒捌玖拾半"):
                num_start -= 1
            
            if num_start < unit_pos:
                # Found a complete quantity - but also check for additional characters after the unit
                # that might be part of the quantity (like "半")
                quantity = line[num_start:unit_pos+len(unit)]
                
                # Look ahead to see if there are additional characters that are part of the quantity
                # Common ones include "半", "强" (meaning strong/extra), etc.
                after_unit_pos = unit_pos + len(unit)
                additional_chars = ""
                while after_unit_pos < len(line) and line[after_unit_pos] in "半强":
                    additional_chars += line[after_unit_pos]
                    after_unit_pos += 1
                
                if additional_chars:
                    quantity = line[num_start:after_unit_pos]  # Include the additional chars
                
                # Look for notes in parentheses after the quantity
                search_pos = after_unit_pos
                notes = ""
                
                # Skip whitespace
                while search_pos < len(line) and line[search_pos] in ' \t　':
                    search_pos += 1
                
                # Check for parentheses
                if search_pos < len(line) and line[search_pos] in '（(':
                    paren_start = search_pos
                    if line[search_pos] == '（':
                        paren_end = line.find('）', paren_start)
                    else:  # '('
                        paren_end = line.find(')', paren_start)
                    
                    if paren_end != -1:
                        notes = line[paren_start+1:paren_end]
                        after_note_pos = paren_end + 1
                    else:
                        after_note_pos = search_pos
                else:
                    after_note_pos = search_pos
                
                matches.append((num_start, after_unit_pos, quantity, notes, after_note_pos))
            
            pos = unit_pos + 1
    
    # Sort matches by position to process in order
    matches.sort(key=lambda x: x[0])
    
    # For each quantity found, look backward to find the herb name
    processed_until = 0
    for start_pos, end_pos, quantity, notes, after_note_pos in matches:
        # Look backward from the start of the quantity to find the herb name
        # Herb name consists of Chinese characters that come right before the quantity
        
        herb_start = start_pos
        # Move backward while we find Chinese characters
        while herb_start > processed_until and '\u4e00' <= line[herb_start-1] <= '\u9fff':
            herb_start -= 1
        
        if herb_start < start_pos:
            herb_name = line[herb_start:start_pos]
            
            ingredients.append({
                "name": herb_name,
                "quantity": quantity,
                "notes": notes
            })
            
            # Update processed position to after this ingredient
            processed_until = after_note_pos
    
    return ingredients


def main():
    parser = argparse.ArgumentParser(description='Extract prescriptions from classical Chinese medical text')
    parser.add_argument('-f', '--file', help='Input file path (use "-" for stdin)', required=True)
    
    args = parser.parse_args()
    
    # Read input text
    if args.file == '-':
        text = sys.stdin.read()
    else:
        try:
            with open(args.file, 'r', encoding='utf-8') as f:
                text = f.read()
        except FileNotFoundError:
            print(f"Error: File '{args.file}' not found.", file=sys.stderr)
            sys.exit(1)
        except UnicodeDecodeError:
            # Try with different encoding
            with open(args.file, 'r', encoding='gbk') as f:
                text = f.read()
    
    # Extract prescriptions
    prescriptions = parse_prescription(text)
    
    # Output as JSON
    import json
    print(json.dumps(prescriptions, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()