#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script to extract prescriptions from "伤寒杂病论"
Entry point: https://www.gushiwen.cn/guwen/book.aspx?id=46653FD803893E4FB8E894B7D24F240F
"""

import requests
from bs4 import BeautifulSoup
import json
import urllib.parse
from typing import List, Dict, Optional


class PrescriptionExtractor:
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
            
            # Character-by-character parsing
            prescriptions = self.parse_content(content)
            print(f"Found {len(prescriptions)} prescriptions on this page")
            return prescriptions
        except Exception as e:
            print(f"Error processing page {url}: {e}")
            return []
    
    def parse_content(self, content: str) -> List[Dict]:
        """Parse content character by character to find prescriptions"""
        prescriptions = []
        i = 0
        
        while i < len(content) - 10:  # Prevent going out of bounds
            # Look for pattern indicating start of prescription: "X汤方" or "X方"
            if self.looks_like_prescription_start(content, i):
                # Extract prescription name
                name_end = self.find_prescription_name_end(content, i)
                if name_end != -1:
                    prescription_name = content[i:name_end].strip()
                    
                    # Extract ingredients starting from after the name
                    herbs_start = name_end
                    herbs_end, herbs = self.extract_herbs(content, herbs_start)
                    
                    if herbs:
                        # Extract preparation method after the herbs
                        how_to_make_start = herbs_end
                        how_to_make, dose_info = self.extract_preparation_method(content, how_to_make_start)
                        
                        prescription = {
                            "name": prescription_name,
                            "ingredients": herbs,
                            "usage": how_to_make,
                            "dosage": dose_info
                        }
                        prescriptions.append(prescription)
            
            i += 1
        
        return prescriptions
    
    def looks_like_prescription_start(self, content: str, pos: int) -> bool:
        """Check if position looks like start of prescription name"""
        # Check for common patterns like "XX汤方", "XX丸方", "XX散方", etc.
        if pos + 2 <= len(content):
            chars = content[pos:pos+4]
            # Look for patterns ending with 方, 汤, 丸, 散, 膏, 丹
            if '方' in chars or '汤' in chars or '丸' in chars or '散' in chars or '膏' in chars or '丹' in chars:
                # Additional check to ensure it's not just a mention but an actual formula
                for pattern in ['汤方', '丸方', '散方', '膏方', '丹方', '方：', '方\n']:
                    if pattern in chars:
                        return True
                # Check if followed by ingredient-like text
                next_part = content[pos:pos+20]
                if any(ingredient in next_part for ingredient in ['甘草', '干姜', '附子', '桂枝', '芍药', '生姜', '大枣']):
                    return True
        return False
    
    def find_prescription_name_end(self, content: str, start_pos: int) -> int:
        """Find where the prescription name ends"""
        i = start_pos
        name_chars = []
        
        # Collect valid name characters until we hit a space, newline, or colon
        while i < len(content) and len(name_chars) < 20:  # Reasonable limit for name length
            char = content[i]
            if char in '\n\r\t ':
                break
            if char in '：:':
                break
            if char in '。.,，！!？?；;':
                break
            name_chars.append(char)
            i += 1
        
        return start_pos + len(''.join(name_chars))
    
    def extract_herbs(self, content: str, start_pos: int) -> tuple:
        """Extract herb list from content starting at position"""
        herbs = []
        i = start_pos
        
        # Skip whitespace and common introductory phrases
        while i < len(content) and content[i] in '\n\r\t ':
            i += 1
            
        # Look for common phrases that introduce ingredients
        if i + 10 < len(content):
            next_part = content[i:i+30]
            if '右' in next_part and ('味' in next_part or '藥' in next_part):
                # Format like "右五味" - find this pattern and work backwards
                right_pos = next_part.find('右')
                if right_pos != -1:
                    i += right_pos
        
        # Parse herb entries character by character
        while i < len(content) - 5:
            herb, consumed = self.parse_single_herb(content, i)
            if herb:
                herbs.append(herb)
                i += consumed
            else:
                # Look for common termination patterns
                term_patterns = ['以水', '煮取', '去滓', '温服', '分温', '顿服', '右']
                found_term = False
                for pattern in term_patterns:
                    if content[i:].startswith(pattern):
                        # Found end of herb list
                        return i, herbs
                i += 1
                
                # Break if we encounter too many non-herb characters
                if len(herbs) > 0 and all(not self.is_herb_char(content[j]) for j in range(i, min(i+50, len(content)))):
                    break
        
        return i, herbs
    
    def parse_single_herb(self, content: str, start_pos: int) -> tuple:
        """Parse a single herb entry"""
        i = start_pos
        
        # Skip initial whitespace
        while i < len(content) and content[i] in '\n\r\t ，,：:':
            i += 1
            
        if i >= len(content):
            return None, 0
        
        # Look for herb name (typically Chinese characters)
        herb_start = i
        herb_name = ""
        
        # Herb name usually consists of 1-4 Chinese characters
        while i < len(content) and self.is_chinese_char(content[i]):
            herb_name += content[i]
            i += 1
            
            # Stop if we encounter amount indicators
            next_chars = content[i:i+5]
            if any(amount_word in next_chars for amount_word in ['两', '钱', '分', '升', '合', '枚', '铢']):
                break
        
        if not herb_name or len(herb_name) > 4:
            return None, 1
        
        # Extract amount
        amount = ""
        amount_start = i
        
        # Skip spaces
        while i < len(content) and content[i] in ' \t':
            i += 1
            
        # Extract amount including units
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
            else:
                amount += char
                i += 1
        
        # Extract memo in parentheses
        memo = ""
        if i < len(content) and content[i] in '（(':
            paren_start = i
            paren_level = 1
            i += 1
            while i < len(content) and paren_level > 0:
                if content[i] in '（(':
                    paren_level += 1
                elif content[i] in '）)':
                    paren_level -= 1
                elif paren_level > 0:
                    memo += content[i]
                i += 1
        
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
    
    def extract_preparation_method(self, content: str, start_pos: int) -> tuple:
        """Extract preparation method and dosage information"""
        i = start_pos
        method = ""
        dosage = ""
        
        # Look for preparation methods starting with common phrases
        prep_keywords = ['右', '以水', '煮', '去滓', '温服', '分温', '顿服', '服']
        found_prep = False
        
        # Find start of preparation instructions
        search_end = min(start_pos + 500, len(content))
        while i < search_end:
            for keyword in prep_keywords:
                if content[i:].startswith(keyword):
                    found_prep = True
                    break
            if found_prep:
                break
            i += 1
        
        if not found_prep:
            return "", ""
        
        # Extract preparation method until we hit end markers
        method_start = i
        end_markers = ['。', '；', '，', '，', '\n', '治', '主之', '若']
        method_length_limit = 300  # Reasonable limit for preparation instructions
        
        method_chars = []
        char_count = 0
        
        while i < len(content) and char_count < method_length_limit:
            char = content[i]
            # Check if this character starts an end marker
            at_end = False
            for marker in end_markers:
                if content[i:].startswith(marker):
                    at_end = True
                    break
            
            if at_end:
                # Check if this seems like a real end by looking at context
                prev_context = content[max(0, i-20):i]
                if '服' in prev_context or '煎' in prev_context or '煮' in prev_context:
                    break
            
            method_chars.append(char)
            i += 1
            char_count += 1
        
        method = ''.join(method_chars).strip()
        
        return method, dosage
    
    def is_chinese_char(self, char: str) -> bool:
        """Check if character is Chinese"""
        return '\u4e00' <= char <= '\u9fff'
    
    def is_chinese_number_or_unit(self, char: str) -> bool:
        """Check if character is Chinese number or unit"""
        chinese_nums = '零一二三四五六七八九十百千万亿'
        chinese_units = '两钱分升合枚铢斤'
        return char in chinese_nums + chinese_units
    
    def is_herb_char(self, char: str) -> bool:
        """Check if character could be part of herb name or amount"""
        return (self.is_chinese_char(char) or 
                char.isdigit() or 
                char in '（）()大小新旧炮炙切劈去皮破片等')
    
    def extract_all_prescriptions(self, base_url: str) -> List[Dict]:
        """Main method to extract all prescriptions from the book"""
        print("Starting prescription extraction...")
        
        # Get all page URLs
        page_urls = self.get_book_pages(base_url)
        
        all_prescriptions = []
        
        for idx, url in enumerate(page_urls):
            print(f"Processing page {idx + 1}/{len(page_urls)}: {url}")
            prescriptions = self.extract_prescriptions_from_page(url)
            all_prescriptions.extend(prescriptions)
        
        print(f"Extraction complete. Found {len(all_prescriptions)} total prescriptions.")
        return all_prescriptions


def main():
    # URL for "伤寒杂病论"
    url = "https://www.gushiwen.cn/guwen/book.aspx?id=46653FD803893E4FB8E894B7D24F240F"
    
    extractor = PrescriptionExtractor()
    
    try:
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