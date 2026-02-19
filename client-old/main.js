import logo_png from './logo.png';
import "./style.css";
import igv from "igv";

// Initial UI Setup
document.querySelector("#app").innerHTML = `
  <div>
    <img src="${logo_png}" class="logo" alt="Discord" />
    <h1>ENCODE Search Chat</h1>
    <div id="chatContainer">
      <div id="chatMessages"></div>
      <input type="text" id="searchQuery" placeholder="Search for ENCODE files with ease using natural language..." />
      <button id="sendButton">Search</button>
    </div>
    <div>
      <input type="text" id="visualizationDescription" placeholder="Describe the visualization, including file url, reference, chromosome, locus, etc..." />
      <button id="constructIGVButton">Visualize</button>
    </div>
    <div id="igvContainer" style="margin-top: 20px; max-width: 1000px;"></div>
  </div>
`;

// Setup the chat interface
setupChatInterface();

function setupChatInterface() {
  document.querySelector('#sendButton').addEventListener('click', handleSend);
  document.querySelector('#constructIGVButton').addEventListener('click', handleConstructIGV);
  console.log('Chat interface set up successfully.');
}

// Logic for Handling Send Button
async function handleSend() {
  const searchQuery = document.querySelector('#searchQuery').value;
  if (!searchQuery) {
    console.log('No search query provided');
    return;
  }

  addMessage("user", searchQuery); // Show user's message

  try {
    console.log(`Sending search query: ${searchQuery}`);
    const response = await fetch('http://localhost:3001/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: searchQuery }),
    });

    if (response.ok) {
      const data = await response.json();
      addMessage("bot", data.response); // Show bot's response
    } else {
      const errorText = await response.text();
      console.log(`Error fetching chat response: ${response.status} ${errorText}`);
      addMessage("bot", "Error processing your request.");
    }
  } catch (error) {
    console.log(`Error fetching chat response: ${error.message}`);
    addMessage("bot", "Error processing your request.");
  }
}

// Logic for Handling Construct IGV Button
async function handleConstructIGV() {
  const visualizationDescription = document.querySelector('#visualizationDescription').value;
  if (!visualizationDescription) {
    console.log('No visualization description provided');
    return;
  }

  try {
    console.log(`Constructing IGV for: ${visualizationDescription}`);
    const response = await fetch('http://localhost:3001/construct_igv', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ visualization_description: visualizationDescription }),
    });

    if (response.ok) {
      const data = await response.json();
      addMessage("bot", data.response); // Show bot's response

      // Initialize IGV browser with the configuration
      const igvContainer = document.querySelector("#igvContainer");
      igvContainer.innerHTML = "";  // Clear any previous IGV instances
      igv.createBrowser(igvContainer, JSON.parse(data.response))
         .then(() => {
           console.log("IGV browser initialized successfully");
         })
         .catch((error) => {
           console.log(`Failed to initialize IGV browser: ${error.message}`);
         });
    } else {
      const errorText = await response.text();
      console.log(`Error constructing IGV: ${response.status} ${errorText}`);
      addMessage("bot", "Error constructing IGV.");
    }
  } catch (error) {
    console.log(`Error constructing IGV: ${error.message}`);
    addMessage("bot", "Error constructing IGV.");
  }
}

// Function to Add Messages to the Chat Container
function addMessage(sender, text) {
  const chatMessages = document.querySelector("#chatMessages");
  const messageDiv = document.createElement("div");
  messageDiv.classList.add(sender === "user" ? "user-message" : "bot-message");
  messageDiv.innerText = text;
  chatMessages.appendChild(messageDiv);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}