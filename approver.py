import base64
import re

def dummy_extract_fields(encoded_pdf):
    text = base64.b64decode(encoded_pdf).decode(errors='ignore')
    fields = {}
    for line in text.splitlines():
        parts = line.split(':')
        if len(parts) == 2:
            key = parts[0].strip().lower()
            value = parts[1].strip()
            fields[key] = value
    return fields

def approve_documents(docs_encoded):
    approvals = {}
    reasons = {}
    extracted = {}

    for key, pdf_b64 in docs_encoded.items():
        fields = dummy_extract_fields(pdf_b64)
        extracted[key] = fields

    # CI Logic: unit_price * quantity = total_price
    if 'CI' in extracted:
        ci = extracted['CI']
        try:
            unit_price = float(ci.get('unit_price', '0'))
            quantity = float(ci.get('quantity', '0'))
            total_price = float(ci.get('total_price', '0'))
            if abs(unit_price * quantity - total_price) < 0.01:
                approvals['CI'] = True
            else:
                reasons.setdefault('CI', []).append("unit_price × quantity ≠ total_price")
        except Exception:
            reasons.setdefault('CI', []).append("Invalid/missing unit_price, quantity, or total_price")

    # PL & BOL Approval Logic: quantity, gross weight, cbm match (cbm tolerance = 0.1)
    if 'PL' in extracted and 'BOL' in extracted:
        pl = extracted['PL']
        bol = extracted['BOL']

        # Normalize key naming
        pl_qty = pl.get('quantity') or pl.get('packages')
        bol_qty = bol.get('quantity') or bol.get('packages')

        qty_match = pl_qty == bol_qty
        weight_match = pl.get('gross weight') == bol.get('gross weight')

        try:
            cbm_diff = abs(float(pl.get('cbm', 0)) - float(bol.get('cbm', 0)))
            cbm_match = cbm_diff <= 0.1
        except Exception:
            cbm_match = False

        if qty_match and weight_match and cbm_match:
            approvals['PL'] = True
            approvals['BOL'] = True
        else:
            if not qty_match:
                reasons.setdefault('PL', []).append("Quantity mismatch with BOL")
                reasons.setdefault('BOL', []).append("Quantity mismatch with PL")
            if not weight_match:
                reasons.setdefault('PL', []).append("Gross Weight mismatch with BOL")
                reasons.setdefault('BOL', []).append("Gross Weight mismatch with PL")
            if not cbm_match:
                reasons.setdefault('PL', []).append("CBM mismatch > 0.1 with BOL")
                reasons.setdefault('BOL', []).append("CBM mismatch > 0.1 with PL")

    # SNS: always approved, collect item names
    approved_items = []
    if 'SNS' in extracted:
        approvals['SNS'] = True
        items = extracted['SNS'].get('item', '')
        serials = extracted['SNS'].get('serial number', '')
        for item in re.split(r'[,\\n;]+', items):
            item = item.strip()
            if item:
                approved_items.append(item)

    # Final Result
    result = {
        "custom_document_status": "Approved" if all(approvals.get(k, False) for k in ['CI', 'PL', 'BOL']) else "Flagged",
        "custom_ci_approval": "✅" if approvals.get("CI") else "❌ " + "; ".join(reasons.get("CI", [])),
        "custom_pl_approval": "✅" if approvals.get("PL") else "❌ " + "; ".join(reasons.get("PL", [])),
        "custom_bol_approval": "✅" if approvals.get("BOL") else "❌ " + "; ".join(reasons.get("BOL", [])),
        "custom_approved_items": ", ".join(sorted(set(approved_items))) if approved_items else ""
    }

    return result
