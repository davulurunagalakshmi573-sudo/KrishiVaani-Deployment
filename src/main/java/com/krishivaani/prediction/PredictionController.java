
package com.krishivaani.prediction;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestTemplate;
import org.springframework.http.*;
import org.springframework.web.util.UriComponentsBuilder;

import java.util.Map;

@RestController
@RequestMapping("/api/prediction")
@CrossOrigin(origins = "*")
public class PredictionController {

    private final RestTemplate restTemplate = new RestTemplate();

    @Value("${ml.service.url:http://127.0.0.1:8000}")
    private String mlServiceUrl;

    // Get available market combinations
    @GetMapping("/options")
    public ResponseEntity<String> getOptions(
            @RequestParam String commodity) {

        String pythonApi = UriComponentsBuilder
                .fromUriString(mlServiceUrl)
                .path("/api/prediction/options")
                .queryParam("commodity", commodity)
                .toUriString();

        ResponseEntity<String> response =
                restTemplate.getForEntity(
                        pythonApi, String.class);

        return ResponseEntity.status(response.getStatusCode())
                .body(response.getBody());
    }

    // Get ML price prediction
    @PostMapping("/predict")
    public ResponseEntity<String> predict(
            @RequestBody Map<String, Object> request) {

        String pythonApi =
                mlServiceUrl + "/api/prediction/predict";

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);

        HttpEntity<Map<String, Object>> entity =
                new HttpEntity<>(request, headers);

        ResponseEntity<String> response =
                restTemplate.postForEntity(
                        pythonApi, entity, String.class);

        return ResponseEntity.status(response.getStatusCode())
                .body(response.getBody());
    }
}
