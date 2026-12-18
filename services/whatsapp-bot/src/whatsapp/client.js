/**
 * WhatsApp Client Utilities
 * Helper functions for WhatsApp operations
 */

const logger = require('../utils/logger');

/**
 * Initialize WhatsApp session
 * @param {string} sessionPath - Path to store session data
 * @returns {Promise<Object>} Session state
 */
async function initializeSession(sessionPath = './session') {
    try {
        const { useMultiFileAuthState } = require('@whiskeysockets/baileys');
        const { state, saveCreds } = await useMultiFileAuthState(sessionPath);
        
        return { state, saveCreds };
    } catch (error) {
        logger.error('Failed to initialize session:', error);
        throw error;
    }
}

/**
 * Send text message via WhatsApp
 * @param {Object} socket - Baileys socket
 * @param {string} to - Recipient number
 * @param {string} message - Message text
 * @returns {Promise<Object>} Message result
 */
async function sendMessage(socket, to, message) {
    try {
        const result = await socket.sendMessage(to, { text: message });
        logger.info(`Message sent to ${to}`);
        return result;
    } catch (error) {
        logger.error('Error sending message:', error);
        throw error;
    }
}

/**
 * Format phone number
 * @param {string} phoneNumber - Raw phone number
 * @returns {string} Formatted phone number
 */
function formatPhoneNumber(phoneNumber) {
    // Remove any non-numeric characters
    let cleaned = phoneNumber.replace(/\D/g, '');
    
    // Add country code if missing (default to Iraq +964)
    if (!cleaned.startsWith('964') && !cleaned.startsWith('+')) {
        cleaned = '964' + cleaned;
    }
    
    return cleaned + '@s.whatsapp.net';
}

module.exports = {
    initializeSession,
    sendMessage,
    formatPhoneNumber
};
