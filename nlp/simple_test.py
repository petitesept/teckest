#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simple test for prescription extraction
"""

def looks_like_prescription_start(content: str, pos: int) -> bool:
    """Check if position looks like start of prescription name"""
    # Look for common prescription patterns in Shang Han Lun
    if pos + 2 <= len(content):
        chars = content[pos:pos+10]  # Look at more characters
        
        # Check for prescription name patterns
        patterns = [
            '汤方', '丸方', '散方', '膏方', '丹方',  # Name + 方
            '方：', '方\n', '方 ',                   # 方 followed by separator
            '汤：',                                 # Name + 汤 followed by colon
        ]
        
        for pattern in patterns:
            if pattern in chars:
                # Additional validation: check if it's followed by ingredients
                following_text = content[pos+len(pattern):pos+len(pattern)+50]
                if any(ingredient in following_text for ingredient in ['甘草', '干姜', '附子', '桂枝', '芍药', '生姜', '大枣']):
                    return True
                # Basic check - if it matches the pattern
                return True
    return False

def extract_prescription_name(content: str, pos: int) -> tuple:
    """Extract the prescription name"""
    # Find the pattern like "XX汤方", "XX丸方", etc.
    name_start = pos
    name_end = pos
    
    # Look for the end of the name pattern
    for pattern in ['汤方', '丸方', '散方', '膏方', '丹方', '方：', '汤：']:
        pattern_pos = content[pos:pos+20].find(pattern)
        if pattern_pos != -1:
            name_end = pos + pattern_pos + len(pattern)
            break
    
    if name_end == pos:
        return "", pos  # No name found
    
    # Extract just the name part (before 方, 汤, etc.)
    name_content = content[name_start:name_end]
    name = ""
    
    # Find where the name part ends (before 方, 汤, etc.)
    for pattern in ['汤方', '丸方', '散方', '膏方', '丹方', '方：', '汤：']:
        if pattern in name_content:
            pattern_idx = name_content.find(pattern)
            name = name_content[:pattern_idx]
            break
    
    # If no specific pattern found, try simpler approach
    if not name and name_content:
        # Find where 方 appears
        if '方' in name_content:
            name = name_content.split('方')[0]
        elif '汤：' in name_content:
            name = name_content.split('汤：')[0]
    
    return name, name_end

def test_with_sample():
    """Test with sample text"""
    sample_text = """桂枝汤方

桂枝三两（去皮） 芍药三两 甘草二两（炙） 生姜三两（切） 大枣十二枚（劈）

右五味，（口父）咀。以水七升，微火煮取三升，去滓，适寒温，服一升。

四逆汤方：

甘草二两（炙）干姜一两半 附子一枚（炮去皮破八片）

右四味，以水三升，煮取一升二合，去滓，分温再服，强人可大附子一枚，干姜三两。"""
    
    print("Testing name extraction:")
    for i in range(len(sample_text)):
        if looks_like_prescription_start(sample_text, i):
            name, name_end = extract_prescription_name(sample_text, i)
            print(f"Found at position {i}: '{name}' (end at {name_end})")
            print(f"Context: ...{sample_text[max(0, i-10):i]}[{name}]{sample_text[name_end:name_end+10]}...")

if __name__ == "__main__":
    test_with_sample()