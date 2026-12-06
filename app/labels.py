"""Hindi labels shared by case history and AI context."""

STATUS_LABELS = {
    "intake": "प्रारंभिक जाँच",
    "inquiry": "जाँच",
    "review": "समीक्षा",
    "approved": "स्वीकृत",
    "rejected": "अस्वीकृत",
    "returned_correction": "सुधार के लिए वापस — उत्तर की प्रतीक्षा",
}

CHECK_LABELS = {
    "notice_status": {
        "unknown": "जानकारी उपलब्ध नहीं",
        "verified": "नोटिस से जुड़ी जाँच दर्ज",
    },
    "objection": {
        "unknown": "जानकारी उपलब्ध नहीं",
        "none": "आपत्ति नहीं — दर्ज",
        "present": "आपत्ति दर्ज",
        "resolved": "आपत्ति के निस्तारण की जानकारी दर्ज",
    },
    "consolidation": {
        "unknown": "जानकारी उपलब्ध नहीं",
        "clear": "स्थिति स्पष्ट — दर्ज",
        "unclear": "पुष्टि आवश्यक",
    },
}
