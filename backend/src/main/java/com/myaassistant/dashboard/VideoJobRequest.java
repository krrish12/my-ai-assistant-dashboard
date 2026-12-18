package com.myaassistant.dashboard;

public record VideoJobRequest(
    String provider,
    String mode,
    String prompt,
    String imageUrl,
    Integer durationSeconds,
    String aspectRatio
) {}
