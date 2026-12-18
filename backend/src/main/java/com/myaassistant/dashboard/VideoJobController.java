package com.myaassistant.dashboard;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/videos")
@CrossOrigin(origins = {"http://localhost:5173", "https://my-ai-assistant-dashboard-7tq2.onrender.com"})
public class VideoJobController {
  private final VideoGenerationService videos;
  @Value("${VIDEO_API_ACCESS_TOKEN:}") private String accessToken;

  public VideoJobController(VideoGenerationService videos) { this.videos = videos; }

  @PostMapping
  public ResponseEntity<Map<String, Object>> create(
      @RequestHeader(value = "X-Video-Access-Token", required = false) String suppliedToken,
      @RequestBody VideoJobRequest request) {
    authorize(suppliedToken);
    return ResponseEntity.accepted().body(videos.create(request));
  }

  @GetMapping("/{jobId}")
  public Map<String, Object> get(
      @RequestHeader(value = "X-Video-Access-Token", required = false) String suppliedToken,
      @PathVariable String jobId) {
    authorize(suppliedToken);
    return videos.get(jobId);
  }

  private void authorize(String suppliedToken) {
    if (accessToken == null || accessToken.isBlank()) {
      throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
          "Video generation is disabled until VIDEO_API_ACCESS_TOKEN is configured on the backend.");
    }
    if (suppliedToken == null || !MessageDigest.isEqual(
        accessToken.getBytes(StandardCharsets.UTF_8),
        suppliedToken.getBytes(StandardCharsets.UTF_8))) {
      throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "A valid video access token is required.");
    }
  }
}
