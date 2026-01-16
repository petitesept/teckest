#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Improved script to extract prescriptions from "伤寒杂病论"
Focuses on character-by-character parsing without regex
"""

from typing import List, Dict, Optional


class ImprovedPrescriptionParser:
    def __init__(self):
        pass
    
    def is_chinese_char(self, char: str) -> bool:
        """Check if character is Chinese"""
        return '\u4e00' <= char <= '\u9fff'
    
    def is_chinese_number_or_unit(self, char: str) -> bool:
        """Check if character is Chinese number or unit"""
        chinese_nums = '零一二三四五六七八九十百千万亿'
        chinese_units = '两钱分升合枚铢斤半'
        return char in chinese_nums + chinese_units
    
    def is_herb_name_char(self, char: str) -> bool:
        """Check if character could be part of a herb name"""
        # Common herb name characters
        herb_chars = '甘草桂枝芍药生姜大枣干姜附子麻黄杏仁石膏知母粳米芒硝大黄厚朴枳实柴胡黄芩半夏人参白术茯苓山药'
        return self.is_chinese_char(char) and char in herb_chars
    
    def looks_like_prescription_start(self, content: str, pos: int) -> bool:
        """Check if position looks like start of prescription name"""
        # Check for common patterns like "XX汤方", "XX丸方", "XX散方", etc.
        if pos + 2 <= len(content):
            chars = content[pos:pos+8]  # Look at more characters
            # Look for patterns ending with 方, 汤, 丸, 散, 膏, 丹
            if any(p in chars for p in ['汤方', '丸方', '散方', '膏方', '丹方', '方：', '方\n', '方 ', '方:', '汤：']):
                return True
            # Check if followed by ingredient-like text
            next_part = content[pos:pos+30]
            if any(ingredient in next_part for ingredient in ['甘草', '干姜', '附子', '桂枝', '芍药', '生姜', '大枣']):
                return True
        return False
    
    def find_prescription_name_end(self, content: str, start_pos: int) -> int:
        """Find where the prescription name ends"""
        i = start_pos
        
        # First, try to find the actual name by looking for known patterns
        # Find "XX汤方", "XX方：" format
        line_end = min(start_pos + 30, len(content))
        line = content[start_pos:line_end]
        
        # Look for common patterns
        for pattern in ['汤方', '丸方', '散方', '膏方', '丹方', '方：', '汤：']:
            idx = line.find(pattern)
            if idx != -1:
                return start_pos + idx + len(pattern)
        
        # If no pattern found, collect valid name characters until we hit a space, newline, or colon
        while i < len(content) and i - start_pos < 20:  # Reasonable limit for name length
            char = content[i]
            if char in '\n\r\t ':
                break
            if char in '：:':
                return i + 1  # Include the colon
            if char in '。.,，！!？?；;':
                break
            if not (self.is_chinese_char(char) or char in '汤散丸膏丹'):
                break
            i += 1
        
        return i
    
    def parse_single_herb(self, content: str, start_pos: int) -> tuple:
        """Parse a single herb entry"""
        i = start_pos
        
        # Skip initial whitespace and punctuation
        while i < len(content) and content[i] in '\n\r\t ，,：:（()）':
            i += 1
            
        if i >= len(content):
            return None, 0
        
        # Look for herb name (typically Chinese characters)
        herb_name = ""
        
        # Herb name usually consists of 1-4 Chinese characters
        name_start = i
        while i < len(content) and self.is_chinese_char(content[i]) and i - name_start < 4:
            herb_name += content[i]
            i += 1
            
            # Stop if we encounter amount indicators or special characters
            next_chars = content[i:i+5]
            if any(amount_word in next_chars for amount_word in ['两', '钱', '分', '升', '合', '枚', '铢', '斤', '半']):
                break
            if content[i:i+1] in '（(':
                break
        
        # If no herb name found, try to match against known herbs
        if not herb_name:
            remaining = content[i:i+10]
            known_herbs = ['甘草', '干姜', '附子', '桂枝', '芍药', '生姜', '大枣', '麻黄', '杏仁', '石膏', '知母', '粳米', '芒硝', '大黄', '厚朴', '枳实', '柴胡', '黄芩', '半夏', '人参', '白术', '茯苓', '山药']
            for herb in known_herbs:
                if remaining.startswith(herb):
                    herb_name = herb
                    i += len(herb)
                    break
        
        if not herb_name or len(herb_name) > 4:
            return None, 1
        
        # Skip spaces after herb name
        while i < len(content) and content[i] in ' \t':
            i += 1
            
        # Extract amount
        amount = ""
        
        # Extract amount including units
        amount_chars = 0
        while i < len(content) and amount_chars < 10:  # Limit amount length
            char = content[i]
            if self.is_chinese_number_or_unit(char) or char.isdigit():
                amount += char
                i += 1
                amount_chars += 1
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
                    amount_chars += 1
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
                    if paren_level > 1:  # Don't include outer parentheses in content
                        paren_content += content[i]
                elif content[i] in '）)':
                    paren_level -= 1
                    if paren_level > 0:  # Don't include outer parentheses in content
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
        
        # Skip whitespace and common introductory phrases
        while i < len(content) and content[i] in '\n\r\t ':
            i += 1
            
        # Look for common phrases that introduce ingredients
        if i + 10 < len(content):
            next_part = content[i:i+100]  # Look further ahead
            if '右' in next_part:
                # Format like "右五味" - find this pattern and work backwards
                right_match_start = next_part.find('右')
                if right_match_start != -1:
                    # Look for patterns like "右X味"
                    for j in range(right_match_start, min(right_match_start + 10, len(next_part))):
                        if next_part[j] in '一二三四五六七八九十':
                            # Found number after 右
                            for k in range(j, min(j + 5, len(next_part))):
                                if next_part[k] in '味藥':
                                    # Found "右X味" pattern, move to after it
                                    pattern_pos = next_part.find('右')
                                    i += pattern_pos
                                    # Skip "右X味" part
                                    while i < len(content) and content[i] != '：' and content[i] != '\n' and content[i] != '，' and content[i] != ' ':
                                        i += 1
                                        if content[i-1] in '味藥':
                                            break
                                    break
                            break
        
        # Parse herb entries character by character
        consecutive_failures = 0
        max_consecutive_failures = 10  # Allow more failures to account for text between herbs
        
        # Define herb detection area - stop when hitting preparation keywords
        prep_keywords = ['以水', '煮', '去滓', '温服', '分温', '顿服', '服', '主治', '主之', '治']
        
        while i < len(content) - 5 and consecutive_failures < max_consecutive_failures:
            # Check if we've reached preparation instructions
            peek_ahead = content[i:i+20]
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
        """Extract preparation method and dosage information"""
        i = start_pos
        method = ""
        
        # Skip initial whitespace
        while i < len(content) and content[i] in '\n\r\t ':
            i += 1
        
        # Look for preparation methods starting with common phrases
        prep_keywords = ['右', '以水', '煮', '去滓', '温服', '分温', '顿服', '服', '㕮咀', '㕮咀以', '纳诸药', '煮取']
        found_prep = False
        
        # Find start of preparation instructions
        search_end = min(start_pos + 1000, len(content))  # Look further ahead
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
        # End markers that indicate end of this preparation
        end_markers = ['。', '；', '\n治', '\n主', '若', '如法', '瘥', '止', '太阳病', '阳明病', '少阳病', '太阴病', '少阴病', '厥阴病']
        method_length_limit = 800  # Reasonable limit for preparation instructions
        
        while i < len(content) and char_count < method_length_limit:
            char = content[i]
            
            # Check if this character starts an end marker
            at_end = False
            for marker in end_markers:
                if content[i:].startswith(marker):
                    # Special handling for certain markers
                    if marker in ['太阳病', '阳明病', '少阳病', '太阴病', '少阴病', '厥阴病']:
                        # These indicate start of next section
                        at_end = True
                    elif marker in ['治', '主之']:
                        # These often indicate end of this prescription
                        # But check context to make sure
                        prev_context = content[max(0, i-len(marker)-10):i]
                        if '服' in prev_context or '煎' in prev_context or '煮' in prev_context:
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
        
        return method, i
    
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
                    
                    # Skip any colons, newlines after the name
                    herbs_start = name_end
                    while herbs_start < len(content) and content[herbs_start] in '：:\n\r\t ':
                        herbs_start += 1
                    
                    # Extract ingredients starting from after the name
                    herbs_end, herbs = self.extract_herbs(content, herbs_start)
                    
                    if herbs:
                        # Extract preparation method after the herbs
                        how_to_make_start = herbs_end
                        how_to_make, final_pos = self.extract_preparation_method(content, how_to_make_start)
                        
                        prescription = {
                            "name": prescription_name,
                            "ingredients": herbs,
                            "preparation": how_to_make,
                            "dosage": None  # Will be extracted separately if available
                        }
                        prescriptions.append(prescription)
                        # Move index past this prescription
                        i = final_pos
                        continue
            
            i += 1
        
        return prescriptions


def test_with_example():
    """Test the parser with the example from the prompt"""
    example_text = """辨太阳病脉证并治上第十三 
太阳之为病，脉浮，头项强痛而恶寒。

太阳病，发热，汗出，恶风，脉缓者，名为中风。

太阳病，或已发热，或未发热，必恶寒，体痛，呕逆，脉阴阳俱紧者，名曰伤寒。

伤寒一日，太阳受之，脉若静者为不传；颇欲吐，若躁烦，脉数急者，此为传也。

伤寒二三日，阳明、少阳证不见者，此为不传也。

桂枝汤方

桂枝三两（去皮） 芍药三两 甘草二两（炙） 生姜三两（切） 大枣十二枚（劈）

右五味，（口父）咀。以水七升，微火煮取三升，去滓，适寒温，服一升。服已须臾，啜热稀粥一升余，以助药力，温覆令一时许，遍身漐漐，微似有汗者益佳，不可令如水流漓，病必不除。若一服汗出病差，停后服，不必尽剂；若不汗，更服依前法；又不汗，后服小促其间，半日许，令三服尽；若病重者，一日一夜服，周时观之。服一剂尽，病证犹在者，更作服；若汗不出，乃服至二三剂。禁生冷、粘滑、肉面、五辛、酒酪、臭恶等物。

太阳病，头痛，发热，汗出，恶风，桂枝汤主之。（方见前）

太阳病，项背强几几，及汗出恶风者，桂枝加葛根汤主之。

桂枝加葛根汤方

葛根四两 芍药二两 桂枝二两（去皮） 甘草二两（炙） 生姜三两（切） 大枣十二枚（劈）

右六味，先以水一斗，煮葛根减二升，去上沫，纳诸药，煮取三升，去滓，温服一升，覆取微似汗，不须啜粥，余如桂枝法将息及禁忌。

甘草干姜汤方

甘草四两（炙） 干姜二两（炮）

右二味，以水三升，煮取一升五合，去滓，分温再服。

芍药甘草汤方

芍药四两 甘草四两（炙）

右二味，以水三升，煮取一升五合，去滓，分温再服之。

调胃承气汤方

甘草一两（炙） 芒硝半斤 大黄四两（酒洗）

右三味，以水三升，煮二物，取一升，去滓，纳芒硝，更上火一两沸，顿服之。

四逆汤方：

甘草二两（炙）干姜一两半 附子一枚（炮去皮破八片）

右四味，以水三升，煮取一升二合，去滓，分温再服，强人可大附子一枚，干姜三两。
"""

    parser = ImprovedPrescriptionParser()
    prescriptions = parser.parse_content(example_text)
    
    print(f"Found {len(prescriptions)} prescriptions:")
    for i, presc in enumerate(prescriptions):
        print(f"\n{i+1}. {presc['name']}")
        print(f"   Ingredients: {presc['ingredients']}")
        print(f"   Preparation: {presc['preparation']}")
    
    # Test with the exact example from the prompt
    shuni_tang = """四逆汤方：

甘草二两（炙）干姜一两半 附子一枚（炮去皮破八片）

右四味，以水三升，煮取一升二合，去滓，分温再服，强人可大附子一枚，干姜三两。"""
    
    print(f"\nTesting with 四逆汤 example:")
    single_prescriptions = parser.parse_content(shuni_tang)
    if single_prescriptions:
        presc = single_prescriptions[0]
        print(f"Name: {presc['name']}")
        print(f"Ingredients: {presc['ingredients']}")
        print(f"Preparation: {presc['preparation']}")
        
        # Compare with expected structure from the prompt
        expected = {
            "name": "四逆汤",
            "ingredients": [
                {"name":"甘草", "quantity":"二两", "notes":"炙"},
                {"name":"干姜","quantity":"一两半","notes":""},
                {"name":"附子","quantity":"一枚","notes":"炮去皮破八片"}
            ],
            "preparation": "右四味，以水三升，煮取一升二合，去滓，分温再服，强人可大附子一枚，干姜三两。",
            "dosage": None
        }
        print(f"\nExpected structure comparison:")
        print(f"  Expected name: 四逆汤")
        print(f"  Actual name: {presc['name']}")
        print(f"  Expected ingredients count: 3")
        print(f"  Actual ingredients count: {len(presc['ingredients'])}")


if __name__ == "__main__":
    test_with_example()