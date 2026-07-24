import re

def validate_luhn(hcn: str) -> bool:
    """Standard Luhn (mod 10) algorithm to validate the 10-digit card number."""
    if not hcn.isdigit() or len(hcn) != 10:
        return False
        
    digits = [int(char) for char in hcn]
    checksum = 0
    
    # In OHIP (and standard Luhn), double every second digit from right to left (starts with index 8, 6, 4, 2, 0)
    for i in range(10):
        val = digits[i]
        if i % 2 == 0:
            val *= 2
            if val > 9:
                val -= 9
        checksum += val
        
    return checksum % 10 == 0

def validate_ohip(hcn: str, ver: str = None) -> dict:
    """
    Validates Ministry of Health OHIP health card format:
    - Number must be 10 numeric digits (e.g. 1234567890) and pass Luhn sum.
    - Version code must be 1 or 2 alphabetic characters (e.g. AA, XY, etc.) if provided.
    """
    if not hcn:
        return {"valid": False, "reason": "Health Card Number is required."}
        
    # Standardize format by stripping spaces/hyphens
    hcn_clean = re.sub(r"[\s\-]", "", hcn)
    
    if len(hcn_clean) != 10:
        return {"valid": False, "reason": f"HCN must be 10 digits (got {len(hcn_clean)})."}
        
    if not hcn_clean.isdigit():
        return {"valid": False, "reason": "HCN must contain numeric digits only."}
        
    if not validate_luhn(hcn_clean):
        return {"valid": False, "reason": "HCN failed checksum verification."}
        
    if ver is not None:
        ver_clean = ver.strip().upper()
        if ver_clean:
            if not ver_clean.isalpha():
                return {"valid": False, "reason": "Version code must be alphabetic letters only."}
            if len(ver_clean) < 1 or len(ver_clean) > 2:
                return {"valid": False, "reason": "Version code must be 1 or 2 characters."}
                
    return {"valid": True, "hcn": hcn_clean}
