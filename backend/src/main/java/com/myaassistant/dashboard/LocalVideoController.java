package com.myaassistant.dashboard;

import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.http.client.MultipartBodyBuilder;

@RestController
@RequestMapping("/api/local-videos")
@CrossOrigin(origins = {"http://localhost:5173", "https://my-ai-assistant-dashboard-7tq2.onrender.com", "https://my-ai-assistant-dashboard.onrender.com"})
public class LocalVideoController {
  private final RestClient http = RestClient.builder()
      .requestFactory(requestFactory())
      .build();

  private static JdkClientHttpRequestFactory requestFactory() {
    HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(10))
        .build();
    JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(client);
    factory.setReadTimeout(Duration.ofSeconds(270));
    return factory;
  }

  @Value("${PYTHON_VIDEO_SERVICE_URL:}") private String pythonServiceUrl;
  @Value("${LOCAL_VIDEO_ACCESS_TOKEN:}") private String pythonAccessToken;
  @Value("${VIDEO_API_ACCESS_TOKEN:}") private String dashboardAccessToken;

  @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
  public ResponseEntity<Map> create(
      @RequestHeader(value = "X-Video-Access-Token", required = false) String suppliedToken,
      @RequestParam String prompt,
      @RequestParam(defaultValue = "9:16") String aspectRatio,
      @RequestParam(defaultValue = "12") int durationSeconds,
      @RequestParam(defaultValue = "auto") String voiceLanguage,
      @RequestParam(required = false) List<MultipartFile> images) {
    authorize(suppliedToken);
    requirePythonConfig();
    MultipartBodyBuilder body = new MultipartBodyBuilder();
    body.part("prompt", prompt);
    body.part("aspect_ratio", aspectRatio);
    body.part("duration_seconds", String.valueOf(durationSeconds));
    if (!List.of("auto", "en", "te", "off").contains(voiceLanguage)) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose auto, English, Telugu, or no narration.");
    }
    body.part("voice_language", voiceLanguage);
    if (images != null) {
      if (images.size() > 8) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Upload at most 8 images.");
      for (MultipartFile image : images) {
        if (image.isEmpty()) continue;
        if (image.getSize() > 12L * 1024 * 1024) {
          throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Each image must be 12 MB or smaller.");
        }
        try {
          String filename = image.getOriginalFilename() == null ? "upload.jpg" : image.getOriginalFilename().replaceAll("[^A-Za-z0-9._-]", "_");
          ByteArrayResource resource = new ByteArrayResource(image.getBytes()) {
            @Override public String getFilename() { return filename; }
          };
          body.part("images", resource).contentType(
              image.getContentType() == null ? MediaType.APPLICATION_OCTET_STREAM : MediaType.parseMediaType(image.getContentType()));
        } catch (Exception error) {
          throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Could not read uploaded image.");
        }
      }
    }
    Map result = http.post().uri(pythonServiceBaseUrl() + "/api/local-video/jobs")
        .header("X-Video-Access-Token", pythonAccessToken)
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(body.build()).retrieve().body(Map.class);
    return ResponseEntity.accepted().body(result);
  }

  @PostMapping(path = "/ai-video/generate", consumes = MediaType.APPLICATION_JSON_VALUE)
  public ResponseEntity<byte[]> generateAiVideo(
      @RequestHeader(value = "X-Video-Access-Token", required = false) String suppliedToken,
      @RequestBody Map<String, Object> request) {
    authorize(suppliedToken);
    requirePythonConfig();
    Object prompt = request.get("prompt");
    if (!(prompt instanceof String text) || text.trim().length() < 5 || text.length() > 1200) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Enter a video prompt between 5 and 1200 characters.");
    }
    byte[] bytes = http.post().uri(pythonServiceBaseUrl() + "/api/ai-video/generate")
        .header("X-Video-Access-Token", pythonAccessToken)
        .contentType(MediaType.APPLICATION_JSON)
        .body(request).retrieve().body(byte[].class);
    return ResponseEntity.ok()
        .contentType(MediaType.parseMediaType("video/mp4"))
        .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"ai-generated-scene.mp4\"")
        .header(HttpHeaders.CACHE_CONTROL, "no-store")
        .body(bytes);
  }

  @GetMapping("/{jobId}")
  public Map status(
      @RequestHeader(value = "X-Video-Access-Token", required = false) String suppliedToken,
      @PathVariable String jobId) {
    authorize(suppliedToken);
    requirePythonConfig();
    return http.get().uri(pythonServiceBaseUrl() + "/api/local-video/jobs/{id}", jobId)
        .header("X-Video-Access-Token", pythonAccessToken).retrieve().body(Map.class);
  }

  @GetMapping("/{jobId}/download")
  public ResponseEntity<byte[]> download(
      @RequestHeader(value = "X-Video-Access-Token", required = false) String suppliedToken,
      @PathVariable String jobId) {
    authorize(suppliedToken);
    requirePythonConfig();
    byte[] bytes = http.get().uri(pythonServiceBaseUrl() + "/api/local-video/jobs/{id}/download", jobId)
        .header("X-Video-Access-Token", pythonAccessToken).retrieve().body(byte[].class);
    return ResponseEntity.ok()
        .contentType(MediaType.parseMediaType("video/mp4"))
        .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"" + jobId + ".mp4\"")
        .body(bytes);
  }

  String pythonServiceBaseUrl() {
    return pythonServiceUrl == null ? "" : pythonServiceUrl.trim().replaceAll("/+$", "");
  }

  @ExceptionHandler(RestClientResponseException.class)
  public ResponseEntity<Map<String, String>> handlePythonResponseError(RestClientResponseException error) {
    HttpStatus status = error.getStatusCode().is4xxClientError()
        ? HttpStatus.valueOf(error.getStatusCode().value())
        : HttpStatus.BAD_GATEWAY;
    String detail = status == HttpStatus.TOO_MANY_REQUESTS
        ? "The local renderer is busy. Please try again shortly."
        : status.is4xxClientError()
            ? "The local renderer rejected the request (HTTP " + status.value() + ")."
            : "The local video service returned an error.";
    try {
      JsonNode upstream = new ObjectMapper().readTree(error.getResponseBodyAsString());
      if (upstream != null && upstream.hasNonNull("detail")) {
        detail = upstream.get("detail").asText();
      }
    } catch (Exception ignored) {
      // Keep the safe fallback message when the Python service response is not JSON.
    }
    return ResponseEntity.status(status).body(Map.of("detail", detail));
  }

  @ExceptionHandler(ResourceAccessException.class)
  public ResponseEntity<Map<String, String>> handlePythonConnectionError(ResourceAccessException error) {
    return ResponseEntity.status(HttpStatus.GATEWAY_TIMEOUT)
        .body(Map.of("detail", "The local video service is unreachable or timed out."));
  }

  private void authorize(String suppliedToken) {
    if (dashboardAccessToken == null || dashboardAccessToken.isBlank()) {
      throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Video access is not configured on the backend.");
    }
    if (suppliedToken == null || !MessageDigest.isEqual(
        dashboardAccessToken.getBytes(StandardCharsets.UTF_8), suppliedToken.getBytes(StandardCharsets.UTF_8))) {
      throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "A valid video access token is required.");
    }
  }

  private void requirePythonConfig() {
    if (pythonServiceUrl == null || pythonServiceUrl.isBlank() || pythonAccessToken == null || pythonAccessToken.isBlank()) {
      throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
          "Local Python video is not connected. Configure PYTHON_VIDEO_SERVICE_URL and LOCAL_VIDEO_ACCESS_TOKEN on the backend.");
    }
  }
}
