#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Clean script to extract prescriptions from "伤寒杂病论"
Focuses on character-by-character parsing without regex
"""

import requests
from bs4 import BeautifulSoup
import json
import urllib.parse
from typing import List, Dict, Optional


class ShangHanLunExtractor:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def get_book_pages(self, url: str) -> List[str]:
        """Get all page URLs for the book - specifically for Shang Han Lun"""
        print(f"Fetching main page: {url}")
        response = self.session.get(url)
        response.encoding = 'utf-8'
        
        soup = BeautifulSoup(response.text, 'html.parser')
        # Find the book content container
        book_cont = soup.find('div', class_='bookcont')
        if not book_cont:
            print("Could not find book content container")
            return []
        
        # Find all chapter links
        links = []
        for link in book_cont.find_all('a', href=True):
            href = link['href']
            full_url = urllib.parse.urljoin(url, href)
            if full_url not in links:
                links.append(full_url)
                
        print(f"Found {len(links)} chapter pages")
        return links  # Return all found pages
    
    def extract_prescriptions_from_page(self, url: str) -> List[Dict]:
        """Extract prescriptions from a single page"""
        print(f"Processing page: {url}")
        try:
            response = self.session.get(url)
            response.encoding = 'utf-8'
            content = response.text
            
            # Parse HTML to get text content
            soup = BeautifulSoup(content, 'html.parser')
            text_content = soup.get_text()
            
            # Extract prescriptions using character-by-character parsing
            prescriptions = self.parse_content(text_content)
            print(f"Found {len(prescriptions)} prescriptions on this page")
            return prescriptions
        except Exception as e:
            print(f"Error processing page {url}: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def is_chinese_char(self, char: str) -> bool:
        """Check if character is Chinese"""
        return '\u4e00' <= char <= '\u9fff'
    
    def is_chinese_number_or_unit(self, char: str) -> bool:
        """Check if character is Chinese number or unit"""
        chinese_nums = '零一二三四五六七八九十百千万亿'
        chinese_units = '两钱分升合枚铢斤半'
        return char in chinese_nums + chinese_units
    
    def looks_like_prescription_start(self, content: str, pos: int) -> bool:
        """Check if position looks like start of prescription name"""
        # Look for the specific pattern: [medicine_name][type] followed by 方
        # e.g., 桂枝汤方, 四逆汤方, etc.
        if pos + 3 <= len(content):
            # Check for patterns like XX汤方, XX丸方, etc.
            next_chars = content[pos:pos+10]
            
            # Known medicine types
            medicine_types = ['汤', '丸', '散', '膏', '丹']
            
            # Look for the pattern [name][type]方
            for med_type in medicine_types:
                # Find positions of the type and 方
                type_pos = next_chars.find(med_type)
                if type_pos != -1:
                    # Check if 方 follows immediately or shortly after
                    possible_end = type_pos + 1
                    if possible_end < len(next_chars) and next_chars[possible_end] == '方':
                        # Verify this is likely a prescription by checking for ingredients nearby
                        following_text = content[pos + possible_end + 1:pos + possible_end + 50]
                        if any(ingredient in following_text for ingredient in ['甘草', '干姜', '附子', '桂枝', '芍药', '生姜', '大枣', '右']):
                            return True
                    elif possible_end + 1 < len(next_chars) and next_chars[possible_end:possible_end+2] == '方：':
                        following_text = content[pos + possible_end + 2:pos + possible_end + 50]
                        if any(ingredient in following_text for ingredient in ['甘草', '干姜', '附子', '桂枝', '芍药', '生姜', '大枣', '右']):
                            return True
                    elif possible_end + 1 < len(next_chars) and next_chars[possible_end:possible_end+2] == '方\n':
                        following_text = content[pos + possible_end + 2:pos + possible_end + 50]
                        if any(ingredient in following_text for ingredient in ['甘草', '干姜', '附子', '桂枝', '芍药', '生姜', '大枣', '右']):
                            return True
        
        return False
    
    def extract_prescription_name(self, content: str, pos: int) -> tuple:
        """Extract the prescription name"""
        # Find the exact pattern like XX汤方, XX丸方, etc.
        next_chars = content[pos:pos+15]
        
        # Known medicine types
        medicine_types = ['汤', '丸', '散', '膏', '丹']
        
        for med_type in medicine_types:
            # Look for the pattern [name][type]方:
            patterns_to_check = [f"{med_type}方：", f"{med_type}方\n", f"{med_type}方 ", f"{med_type}方"]
            
            for pattern in patterns_to_check:
                pattern_pos = next_chars.find(pattern)
                if pattern_pos != -1:
                    # Extract the name part (before the type)
                    name_part = next_chars[:pattern_pos+1]  # Include the type character
                    # Find where the name starts by looking backwards from the type
                    name_start_pos = 0
                    for i in range(len(name_part)-1, -1, -1):
                        if not self.is_chinese_char(name_part[i]):
                            name_start_pos = i + 1
                            break
                    
                    name = name_part[name_start_pos:]
                    full_pattern_len = len(pattern)
                    return name.strip(), pos + pattern_pos + full_pattern_len
        
        # If no specific pattern found, return empty
        return "", pos
    
    def parse_single_herb(self, content: str, start_pos: int) -> tuple:
        """Parse a single herb entry"""
        i = start_pos
        
        # Skip initial whitespace and punctuation
        while i < len(content) and content[i] in '\n\r\t ，,：:（()）':
            i += 1
            
        if i >= len(content):
            return None, 0
        
        # Look for herb name among known herbs first
        herb_name = ""
        remaining = content[i:i+15]  # Look ahead
        
        known_herbs = ['甘草', '干姜', '附子', '桂枝', '芍药', '生姜', '大枣', '麻黄', '杏仁', '石膏', 
                      '知母', '粳米', '芒硝', '大黄', '厚朴', '枳实', '柴胡', '黄芩', '半夏', '人参', 
                      '白术', '茯苓', '山药', '当归', '川芎', '桃仁', '红花', '丹参', '麦冬', '五味子',
                      '黄芪', '党参', '苍术', '陈皮', '青皮', '木香', '香附', '延胡索', '乳香', '没药',
                      '阿胶', '龟板', '鳖甲', '牡蛎', '龙骨', '磁石', '朱砂', '雄黄', '硫磺', '铅丹']
        
        found_herb = False
        for herb in known_herbs:
            if remaining.startswith(herb):
                herb_name = herb
                i += len(herb)
                found_herb = True
                break
        
        if not found_herb:
            # Fallback: try to detect herb by looking for amount after it
            name_start = i
            name_chars = []
            while i < len(content) and self.is_chinese_char(content[i]) and i - name_start < 4:
                name_chars.append(content[i])
                i += 1
                # Check if followed by amount
                next_part = content[i:i+10]
                if any(unit in next_part for unit in ['两', '钱', '分', '升', '合', '枚', '铢', '斤', '半']):
                    herb_name = ''.join(name_chars)
                    found_herb = True
                    break
            
            if not found_herb:
                return None, 1
        
        # Skip spaces after herb name
        while i < len(content) and content[i] in ' \t':
            i += 1
            
        # Extract amount
        amount = ""
        while i < len(content):
            char = content[i]
            if self.is_chinese_number_or_unit(char) or char.isdigit():
                amount += char
                i += 1
            elif char in '（(':
                # Found parentheses with additional info
                break
            elif char in ' \t，,：:.。':
                # End of amount
                break
            elif char in '（）()':
                # Skip these
                i += 1
            else:
                # Check if it's still part of the amount or processing instruction
                if self.is_chinese_char(char) and any(c in '大小新旧炮炙切劈去皮破片' for c in char):
                    amount += char
                    i += 1
                else:
                    break
        
        # Skip spaces
        while i < len(content) and content[i] in ' \t':
            i += 1
        
        # Extract memo in parentheses
        memo = ""
        if i < len(content) and content[i] in '（(':
            paren_start = i
            paren_level = 1
            i += 1
            paren_content = ""
            while i < len(content) and paren_level > 0:
                if content[i] in '（(':
                    paren_level += 1
                    if paren_level > 1:
                        paren_content += content[i]
                elif content[i] in '）)':
                    paren_level -= 1
                    if paren_level > 0:
                        paren_content += content[i]
                elif paren_level > 0:
                    paren_content += content[i]
                i += 1
            
            memo = paren_content.strip()
        
        # Clean up memo
        memo = memo.strip('（）() ')
        
        if herb_name:
            herb_entry = {
                "name": herb_name,
                "quantity": amount,
                "notes": memo
            }
            return herb_entry, i - start_pos
        
        return None, 1
    
    def extract_herbs(self, content: str, start_pos: int) -> tuple:
        """Extract herb list from content starting at position"""
        herbs = []
        i = start_pos
        
        # Skip whitespace after prescription name
        while i < len(content) and content[i] in '\n\r\t ：:':
            i += 1
        
        # Look for "右X味" pattern which indicates number of ingredients
        right_area = content[i:i+100]
        if '右' in right_area:
            # Skip to after the "右X味" pattern if present
            right_pos = right_area.find('右')
            temp_i = i + right_pos
            # Find the end of the "右X味" pattern
            while temp_i < len(content) and content[temp_i] != '：' and content[temp_i] != '\n' and temp_i - (i + right_pos) < 20:
                temp_i += 1
                if content[temp_i-1] in '味藥':
                    i = temp_i
                    break
        
        # Parse herb entries character by character
        consecutive_failures = 0
        max_consecutive_failures = 10  # Allow more failures
        
        # Define preparation keywords that signal end of herb list
        # Note: '右' is handled specially since it appears in '右X味' which indicates ingredients count
        prep_keywords = ['以水', '煮', '去滓', '温服', '分温', '顿服', '服', '主治', '主之', '治', '㕮咀']
        
        while i < len(content) - 5 and consecutive_failures < max_consecutive_failures:
            # Check if we've reached preparation instructions
            peek_ahead = content[i:i+20]
            
            # Handle '右' specially - it can appear in '右X味' which indicates ingredient count
            # but also at the beginning of preparation instructions
            if '右' in peek_ahead:
                # Check if it's '右X味' pattern (ingredient count indicator)
                right_pos = peek_ahead.find('右')
                right_substring = content[i+right_pos:i+right_pos+10]  # Look ahead 10 chars
                # Check if it matches the pattern '右[digits/chars]味'
                import re
                # We can't use re, so let's do it manually
                if right_pos != -1:
                    # Check for '右X味' or '右XX味' pattern
                    # Look for characters that could be numbers: 一二三四五六七八九十 etc.
                    temp_pos = i + right_pos + 1  # After '右'
                    # Count digits or Chinese numbers
                    num_chars = 0
                    while temp_pos < len(content) and num_chars < 5:  # Max 5 digits
                        if content[temp_pos] in '一二三四五六七八九十百千万亿零' or content[temp_pos].isdigit():
                            num_chars += 1
                            temp_pos += 1
                        else:
                            break
                    # If followed by 味, 药, etc., it's likely '右X味' pattern
                    if temp_pos < len(content) and content[temp_pos] in '味藥':
                        # This is '右X味' pattern, skip to after the colon/newline
                        while temp_pos < len(content) and content[temp_pos] not in '：\n\r\t ':
                            temp_pos += 1
                            if content[temp_pos-1] in '味藥':
                                break
                        i = temp_pos
                        continue  # Continue parsing herbs after '右X味'
            
            # Check for other prep keywords
            if any(keyword in peek_ahead for keyword in prep_keywords):
                break
                
            herb, consumed = self.parse_single_herb(content, i)
            if herb:
                herbs.append(herb)
                i += consumed
                consecutive_failures = 0  # Reset counter on success
            else:
                i += 1
                consecutive_failures += 1
        
        return i, herbs
    
    def extract_preparation_method(self, content: str, start_pos: int) -> tuple:
        """Extract preparation method"""
        i = start_pos
        method = ""
        
        # Skip initial whitespace
        while i < len(content) and content[i] in '\n\r\t ':
            i += 1
        
        # Look for preparation instructions starting with common phrases
        prep_keywords = ['右', '以水', '煮', '去滓', '温服', '分温', '顿服', '服', '㕮咀', '纳诸药', '煮取']
        found_prep = False
        
        search_end = min(start_pos + 1000, len(content))
        while i < search_end:
            for keyword in prep_keywords:
                if content[i:].startswith(keyword):
                    found_prep = True
                    break
            if found_prep:
                break
            i += 1
        
        if not found_prep:
            return "", i
        
        # Extract preparation method until we hit end markers
        method_chars = []
        char_count = 0
        # End markers that indicate end of preparation instructions
        end_markers = ['。', '；', '\n太阳病', '\n阳明病', '\n少阳病', '\n太阴病', '\n少阴病', '\n厥阴病', 
                      '若', '如法', '瘥', '止', '治', '主之', '太阳病', '阳明病', '少阳病', '太阴病', '少阴病', '厥阴病', 
                      '（', '，']
        method_length_limit = 800
        
        while i < len(content) and char_count < method_length_limit:
            char = content[i]
            
            # Check if this character starts an end marker
            at_end = False
            for marker in end_markers:
                if content[i:].startswith(marker):
                    # Special handling for disease patterns
                    if marker in ['\n太阳病', '\n阳明病', '\n少阳病', '\n太阴病', '\n少阴病', '\n厥阴病',
                                  '太阳病', '阳明病', '少阳病', '太阴病', '少阴病', '厥阴病']:
                        at_end = True
                    elif marker in ['治', '主之']:
                        # Only end if we're in a preparation context
                        prev_context = content[max(0, i-15):i]
                        if any(word in prev_context for word in ['服', '煮', '去滓', '温服', '分温']):
                            at_end = True
                    elif marker == '，' and '以水' in content[max(0, i-20):i]:
                        # If we see a comma after preparation instructions started with 以水, likely end
                        at_end = True
                    else:
                        at_end = True
                    break
            
            if at_end:
                break
            
            method_chars.append(char)
            i += 1
            char_count += 1
        
        method = ''.join(method_chars).strip()
        
        # Add the period back if it was the reason for stopping
        if i < len(content) and content[i] == '。':
            method += '。'
        
        return method, i
    
    def parse_content(self, content: str) -> List[Dict]:
        """Parse content character by character to find prescriptions"""
        prescriptions = []
        i = 0
        
        while i < len(content) - 10:
            if self.looks_like_prescription_start(content, i):
                # Extract prescription name
                name, name_end = self.extract_prescription_name(content, i)
                if name:
                    # Extract ingredients starting from after the name
                    herbs_start = name_end
                    herbs_end, herbs = self.extract_herbs(content, herbs_start)
                    
                    if herbs:
                        # Extract preparation method after the herbs
                        prep_start = herbs_end
                        prep_method, final_pos = self.extract_preparation_method(content, prep_start)
                        
                        prescription = {
                            "name": name.strip(),
                            "ingredients": herbs,
                            "preparation": prep_method,
                            "dosage": None
                        }
                        prescriptions.append(prescription)
                        i = final_pos
                        continue
            
            i += 1
        
        return prescriptions

    def extract_all_prescriptions(self, base_url: str) -> List[Dict]:
        """Main method to extract all prescriptions from the book"""
        print("Starting prescription extraction...")
        
        # Get all page URLs
        page_urls = self.get_book_pages(base_url)
        
        all_prescriptions = []
        
        # Process only a few pages for testing initially
        for idx, url in enumerate(page_urls[:3]):  # Limit to first 3 pages for testing
            print(f"Processing page {idx + 1}/{min(3, len(page_urls))}: {url}")
            prescriptions = self.extract_prescriptions_from_page(url)
            all_prescriptions.extend(prescriptions)
        
        print(f"Extraction complete. Found {len(all_prescriptions)} total prescriptions.")
        return all_prescriptions


def test_with_sample():
    """Test with sample text"""
    sample_text = """桂枝汤方

桂枝三两（去皮） 芍药三两 甘草二两（炙） 生姜三两（切） 大枣十二枚（劈）

右五味，（口父）咀。以水七升，微火煮取三升，去滓，适寒温，服一升。

四逆汤方：

甘草二两（炙）干姜一两半 附子一枚（炮去皮破八片）

右四味，以水三升，煮取一升二合，去滓，分温再服，强人可大附子一枚，干姜三两。"""
    
    extractor = ShangHanLunExtractor()
    prescriptions = extractor.parse_content(sample_text)
    
    print(f"Test - Found {len(prescriptions)} prescriptions:")
    for i, presc in enumerate(prescriptions):
        print(f"\n{i+1}. Name: {presc['name']}")
        print(f"   Ingredients: {presc['ingredients']}")
        print(f"   Preparation: {presc['preparation']}")


def main():
    # URL for "伤寒杂病论"
    url = "https://www.gushiwen.cn/guwen/book.aspx?id=46653FD803893E4FB8E894B7D24F240F"
    
    extractor = ShangHanLunExtractor()
    
    try:
        # Run test first
        print("Running test with sample data...")
        test_with_sample()
        
        print("\n" + "="*50)
        print("Now running full extraction...")
        
        prescriptions = extractor.extract_all_prescriptions(url)
        
        # Save to JSON file
        output_file = '/workspace/nlp/prescriptions.json'
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(prescriptions, f, ensure_ascii=False, indent=2)
        
        print(f"Prescriptions extracted and saved to {output_file}")
        print(f"Total prescriptions found: {len(prescriptions)}")
        
        # Print sample
        if prescriptions:
            print("\nSample prescription:")
            print(json.dumps(prescriptions[0], ensure_ascii=False, indent=2))
    
    except Exception as e:
        print(f"Error during extraction: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()