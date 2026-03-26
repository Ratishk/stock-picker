from earnings_tone_intelligence.services.text_features import TextFeatureExtractor


def test_positive_language_scores_higher_than_cautious_language():
    extractor = TextFeatureExtractor()
    positive = extractor.analyze_text(
        "We delivered record growth, remain confident, and expect strong momentum next year."
    )
    cautious = extractor.analyze_text(
        "We remain prudent, uncertain, and may face challenging demand conditions."
    )

    assert positive.sentiment_score > cautious.sentiment_score
    assert positive.forward_looking_score >= cautious.forward_looking_score


def test_catalyst_classifier_detects_partnerships():
    extractor = TextFeatureExtractor()
    category, score = extractor.classify_catalyst(
        "The company announced a strategic partnership and long-term supply agreement."
    )

    assert category == "partnership"
    assert score > 0

