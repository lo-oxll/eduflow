/**
 * EduFlow WhatsApp Bot
 * Main entry point for WhatsApp bot service using Baileys library
 */

require('dotenv').config();
const express = require('express');
const cors = require('cors');
const { default: makeWASocket, useMultiFileAuthState, DisconnectReason } = require('@whiskeysockets/baileys');
const qrcode = require('qrcode-terminal');
const { handleIncomingMessage } = require('./handlers/commands');
const { initializeSession } = require('./whatsapp/client');
const logger = require('./utils/logger');

const app = express();
const PORT = process.env.PORT || 3000;

// Middleware
app.use(cors());
app.use(express.json());

// Store connection state
let socket = null;
let connectionState = 'disconnected';

/**
 * Initialize WhatsApp Socket
 */
async function connectToWhatsApp() {
    try {
        const { state, saveCreds } = await useMultiFileAuthState(process.env.WHATSAPP_SESSION_PATH || './session');
        
        socket = makeWASocket({
            auth: state,
            browser: ['EduFlow Bot', 'Chrome', '1.0.0'],  // Custom browser identity
        });

        // Handle credentials update
        socket.ev.on('creds.update', saveCreds);

        // Handle connection updates
        socket.ev.on('connection.update', async (update) => {
            const { connection, lastDisconnect, qr } = update;

            if (qr) {
                // Generate QR code for authentication
                console.log('\n=== Scan QR Code to Connect ===');
                qrcode.generate(qr, { small: true });
                console.log('===============================\n');
                connectionState = 'waiting_for_auth';
            }

            if (connection === 'close') {
                connectionState = 'disconnected';
                const shouldReconnect = lastDisconnect.error?.output?.statusCode !== DisconnectReason.loggedOut;
                
                logger.info('Connection closed. Reconnecting:', shouldReconnect);
                
                if (shouldReconnect) {
                    setTimeout(connectToWhatsApp, 5000);
                }
            } else if (connection === 'open') {
                connectionState = 'connected';
                logger.info('WhatsApp connection established successfully!');
            }
        });

        // Handle incoming messages
        socket.ev.on('messages.upsert', async ({ messages }) => {
            for (const message of messages) {
                if (message.key.fromMe || message.messageStubType) continue;
                
                try {
                    await handleIncomingMessage(socket, message);
                } catch (error) {
                    logger.error('Error handling message:', error);
                }
            }
        });

    } catch (error) {
        logger.error('Failed to connect to WhatsApp:', error);
        setTimeout(connectToWhatsApp, 5000);
    }
}

/**
 * Health Check Endpoint
 */
app.get('/health', (req, res) => {
    res.json({
        status: 'healthy',
        service: 'whatsapp-bot',
        version: '1.0.0',
        connection_state: connectionState
    });
});

/**
 * Root Endpoint
 */
app.get('/', (req, res) => {
    res.json({
        message: 'EduFlow WhatsApp Bot Service',
        version: '1.0.0',
        connection_state: connectionState,
        endpoints: {
            health: '/health',
            send_message: '/api/v1/send-message'
        }
    });
});

/**
 * Send Message API Endpoint
 */
app.post('/api/v1/send-message', async (req, res) => {
    try {
        const { to, message } = req.body;

        if (!to || !message) {
            return res.status(400).json({
                success: false,
                error: 'Missing required fields: to, message'
            });
        }

        if (connectionState !== 'connected' || !socket) {
            return res.status(503).json({
                success: false,
                error: 'WhatsApp not connected'
            });
        }

        // Send message
        const result = await socket.sendMessage(to, { text: message });
        
        res.json({
            success: true,
            message_id: result?.key?.id,
            timestamp: new Date().toISOString()
        });

    } catch (error) {
        logger.error('Error sending message:', error);
        res.status(500).json({
            success: false,
            error: error.message
        });
    }
});

/**
 * Get Connection Status
 */
app.get('/api/v1/connection-status', (req, res) => {
    res.json({
        state: connectionState,
        connected: connectionState === 'connected',
        socket_exists: !!socket
    });
});

// Start server
app.listen(PORT, () => {
    logger.info(`WhatsApp Bot server started on port ${PORT}`);
    
    // Connect to WhatsApp
    connectToWhatsApp();
});

// Graceful shutdown
process.on('SIGTERM', () => {
    logger.info('Shutting down...');
    if (socket) {
        socket.end();
    }
    process.exit(0);
});
