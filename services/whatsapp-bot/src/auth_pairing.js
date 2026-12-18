/**
 * EduFlow WhatsApp Bot - Pairing Code Authentication
 * Alternative authentication method using phone number pairing code
 */

require('dotenv').config();
const { default: makeWASocket, useMultiFileAuthState } = require('@whiskeysockets/baileys');
const readline = require('readline');
const logger = require('./utils/logger');

const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout
});

async function authenticateWithPairingCode() {
    try {
        console.log('\n🔐 EduFlow WhatsApp Bot - Pairing Code Authentication\n');
        console.log('This method uses a phone number to generate a pairing code.');
        console.log('You will enter this code in your WhatsApp mobile app.\n');

        // Get phone number from user
        const phoneNumber = await new Promise((resolve) => {
            rl.question('Enter your WhatsApp phone number (with country code, e.g., 9647701234567): ', (answer) => {
                resolve(answer.trim());
            });
        });

        if (!phoneNumber || phoneNumber.length < 10) {
            console.error('❌ Invalid phone number. Please include country code without + sign.');
            rl.close();
            return;
        }

        console.log(`\n📱 Authenticating with phone number: ${phoneNumber}\n`);

        // Initialize auth state
        const { state, saveCreds } = await useMultiFileAuthState(
            process.env.WHATSAPP_SESSION_PATH || './session'
        );

        // Create socket
        const socket = makeWASocket({
            auth: state,
            browser: ['EduFlow Bot', 'Chrome', '1.0.0'],
        });

        // Handle credentials update
        socket.ev.on('creds.update', saveCreds);

        // Handle connection updates
        socket.ev.on('connection.update', async (update) => {
            const { connection, lastDisconnect } = update;

            if (connection === 'close') {
                const shouldReconnect = lastDisconnect.error?.output?.statusCode !== 401;
                
                if (shouldReconnect) {
                    console.log('⚠️  Connection closed. Reconnecting...');
                    setTimeout(() => authenticateWithPairingCode(), 3000);
                } else {
                    console.error('❌ Authentication failed. Please try again.');
                    rl.close();
                    process.exit(1);
                }
            } else if (connection === 'open') {
                console.log('\n✅ WhatsApp connection established successfully!');
                console.log('🎉 Your bot is now authenticated and ready to send messages!\n');
                rl.close();
                
                // Keep the process running
                setInterval(() => {}, 1000);
            }
        });

        // Wait for socket to be ready
        await new Promise((resolve) => setTimeout(resolve, 3000));

        // Request pairing code
        console.log('⏳ Generating pairing code...\n');
        
        try {
            const code = await socket.requestPairingCode(phoneNumber);
            
            console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━');
            console.log('📋 YOUR PAIRING CODE IS:');
            console.log('');
            console.log(`   ${code}`);
            console.log('');
            console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━');
            console.log('\n📲 Instructions:');
            console.log('1. Open WhatsApp on your phone');
            console.log('2. Go to Settings > Linked Devices');
            console.log('3. Tap "Link a Device"');
            console.log('4. Enter the code shown above');
            console.log('5. Wait for confirmation\n');
            console.log('⏰ The code expires in 2 minutes. If it expires, restart this script.\n');
            
        } catch (error) {
            console.error('❌ Failed to generate pairing code:', error.message);
            console.log('\n💡 Tip: Make sure your phone number is correct and includes country code.');
            rl.close();
            process.exit(1);
        }

    } catch (error) {
        console.error('❌ Authentication error:', error);
        rl.close();
        process.exit(1);
    }
}

// Start authentication
authenticateWithPairingCode();

// Handle graceful shutdown
process.on('SIGINT', () => {
    console.log('\n\n👋 Authentication cancelled.');
    rl.close();
    process.exit(0);
});
