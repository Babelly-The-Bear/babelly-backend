const {onObjectFinalized} = require("firebase-functions/v2/storage");
const {logger} = require("firebase-functions");
const axios = require("axios");

// Your backend API URL - update this with your actual deployment URL
const BACKEND_API_URL = process.env.BACKEND_API_URL || "http://localhost:8080";

/**
 * Triggered when a file is uploaded to Firebase Storage
 * Automatically triggers analysis of baby audio recordings
 */
exports.onAudioUpload = onObjectFinalized({
  bucket: "your-project-id.appspot.com", // Replace with your bucket name
}, async (event) => {
  const filePath = event.data.name;
  const contentType = event.data.contentType;

  logger.info(`File uploaded: ${filePath}, Content-Type: ${contentType}`);

  // Check if this is an audio file in the audio_recordings folder
  if (!filePath.startsWith("audio_recordings/")) {
    logger.info("File is not in audio_recordings folder, ignoring");
    return;
  }

  // Check if it's an audio file
  const audioTypes = ["audio/wav", "audio/mpeg", "audio/mp4", "audio/aac"];
  if (!audioTypes.includes(contentType)) {
    logger.info(`File is not an audio file: ${contentType}, ignoring`);
    return;
  }

  // Extract session ID from file path
  // Expected path: audio_recordings/{user_id}/{child_id}/{session_id}.ext
  const pathParts = filePath.split("/");
  if (pathParts.length < 4) {
    logger.error("Invalid file path structure");
    return;
  }

  const fileName = pathParts[pathParts.length - 1];
  const sessionId = fileName.split(".")[0]; // Remove extension

  if (!sessionId) {
    logger.error("Could not extract session ID from file path");
    return;
  }

  try {
    // Call the webhook endpoint on your backend
    const webhookUrl = `${BACKEND_API_URL}/webhooks/firebase-upload`;
    
    const payload = {
      name: filePath,
      bucket: event.data.bucket,
      contentType: contentType,
      size: event.data.size,
      timeCreated: event.data.timeCreated,
      session_id: sessionId,
      event_type: "object.finalize"
    };

    logger.info(`Calling webhook: ${webhookUrl} with session_id: ${sessionId}`);

    const response = await axios.post(webhookUrl, payload, {
      headers: {
        "Content-Type": "application/json",
      },
      timeout: 30000, // 30 second timeout
    });

    logger.info(`Webhook response: ${response.status} - ${JSON.stringify(response.data)}`);

    // Optionally trigger automatic analysis
    if (response.data.status === "success") {
      const analysisUrl = `${BACKEND_API_URL}/webhooks/firebase-analysis-trigger`;
      
      try {
        const analysisResponse = await axios.post(analysisUrl, {
          session_id: sessionId,
          firebase_path: filePath
        }, {
          headers: {
            "Content-Type": "application/json",
          },
          timeout: 60000, // 60 second timeout for analysis
        });

        logger.info(`Analysis trigger response: ${analysisResponse.status} - ${JSON.stringify(analysisResponse.data)}`);
      } catch (analysisError) {
        logger.error(`Failed to trigger analysis: ${analysisError.message}`);
        // Don't fail the whole function if analysis fails
      }
    }

  } catch (error) {
    logger.error(`Failed to call webhook: ${error.message}`);
    if (error.response) {
      logger.error(`Response status: ${error.response.status}`);
      logger.error(`Response data: ${JSON.stringify(error.response.data)}`);
    }
  }
});

/**
 * HTTP function to manually trigger analysis for a specific recording
 */
exports.triggerAnalysis = require("firebase-functions/v2/https").onRequest(async (req, res) => {
  // Enable CORS
  res.set("Access-Control-Allow-Origin", "*");
  res.set("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.set("Access-Control-Allow-Headers", "Content-Type");

  if (req.method === "OPTIONS") {
    res.status(204).send("");
    return;
  }

  if (req.method !== "POST") {
    res.status(405).send("Method not allowed");
    return;
  }

  const {session_id, firebase_path} = req.body;

  if (!session_id) {
    res.status(400).json({error: "session_id is required"});
    return;
  }

  try {
    const analysisUrl = `${BACKEND_API_URL}/webhooks/firebase-analysis-trigger`;
    
    const response = await axios.post(analysisUrl, {
      session_id: session_id,
      firebase_path: firebase_path
    }, {
      headers: {
        "Content-Type": "application/json",
      },
      timeout: 60000,
    });

    logger.info(`Manual analysis trigger response: ${response.status} - ${JSON.stringify(response.data)}`);
    
    res.json({
      success: true,
      session_id: session_id,
      backend_response: response.data
    });

  } catch (error) {
    logger.error(`Failed to trigger manual analysis: ${error.message}`);
    
    res.status(500).json({
      error: "Failed to trigger analysis",
      message: error.message,
      session_id: session_id
    });
  }
});
