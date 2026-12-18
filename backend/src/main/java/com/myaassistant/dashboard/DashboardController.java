package com.myaassistant.dashboard;
import java.util.Map;
import org.springframework.web.bind.annotation.*;
@RestController
@RequestMapping("/api")
@CrossOrigin(origins = {"http://localhost:5173", "https://my-ai-assistant-dashboard-7tq2.onrender.com", "https://my-ai-assistant-dashboard.onrender.com"})
public class DashboardController {
  @GetMapping("/health")
  public Map<String,Object> health() { return Map.of("status","ok","service","my-ai-assistant-dashboard"); }

  // Snapshot endpoint is intentionally labelled as historical; replace with authenticated
  // YouTube Analytics API data after OAuth consent and secure token storage are configured.
  @GetMapping("/snapshot")
  public Map<String,Object> snapshot() {
    return Map.of(
      "channel", Map.of("title","krishna s","handle","@krrish8312","subscribers",43),
      "period", Map.of("startDate","2026-11-20","endDate","2026-12-17"),
      "totals", Map.of("netSubscribers",33,"shortsViews",38453,"watchMinutes",4089,"engagedViews",15525),
      "shorts", Map.of("subscribersGained",27,"subscribersLost",0,"averageViewDurationSeconds",13,"averageViewPercentage",97.42),
      "unclassified", Map.of("subscribersGained",10,"subscribersLost",4),
      "liveData", false
    );
  }
}
