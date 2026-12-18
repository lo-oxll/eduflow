/**
 * EduFlow WhatsApp Bot - Automated Pairing Code Generation
 * This script automatically generates a pairing code without interactive input
 */

require('dotenv').config();
const { default: makeWASocket, useMultiFileAuthState } = require('@whiskeysockets/baileys');

async function generatePairingCode(phoneNumber) {
    try {
        console.log('\n🔐 EduFlow WhatsApp Bot - Pairing Code Generation\n');
        console.log(`📱 Phone Number: ${phoneNumber}\n`);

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

        // Wait for socket to be ready
        console.log('⏳ Initializing connection...\n');
        await new Promise((resolve) => setTimeout(resolve, 8000));

        // Request pairing code with retry logic
        console.log('⏳ Generating pairing code...\n');
        
        let retries = 5;
        let code = null;
        
        while (retries > 0 && !code) {
            try {
                console.log(`🔄 Attempting to request pairing code... (${retries} attempts remaining)`);
                code = await socket.requestPairingCode(phoneNumber);
                console.log('✅ Successfully generated pairing code!\n');
            } catch (error) {
                retries--;
                if (retries > 0) {
                    console.log(`⚠️  Connection issue, retrying in 5 seconds... (${retries} attempts left)\n`);
                    await new Promise((resolve) => setTimeout(resolve, 5000));
                } else {
                    throw error;
                }
            }
        }
        
        console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━');
        console.log('📋 YOUR PAIRING CODE IS:');
        console.log('');
        console.log(`   ${code}`);
        console.log('');
        console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━');
        console.log('\n📲 Instructions / تعليمات:');
        console.log('1. Open WhatsApp on your phone / افتح واتساب على هاتفك');
        console.log('2. Go to Settings > Linked Devices / اذهب إلى الإعدادات > الأجهزة المرتبطة');
        console.log('3. Tap "Link a Device" / اضغط على "ربط جهاز"');
        console.log('4. Enter the code shown above / أدخل الرمز المذكور أعلاه');
        console.log('5. Wait for confirmation / انتظر التأكيد\n');
        console.log('⏰ The code expires in 2 minutes / ينتهي الرمز خلال دقيقتين\n');
        
        // Keep process alive for a bit to allow connection
        setTimeout(() => {
            console.log('\n✅ Pairing code generated successfully!');
            console.log('Please enter the code in WhatsApp on your phone now.\n');
            process.exit(0);
        }, 10000);

    } catch (error) {
        console.error('❌ Authentication error:', error);
        process.exit(1);
    }
}

// Get phone number from command line argument or use default
const phoneNumber = process.argv[2] || '9647714523377';

if (!phoneNumber || phoneNumber.length < 10) {
    console.error('❌ Invalid phone number. Usage: node generate_pairing_code.js [phone_number]');
    console.error('Example: node generate_pairing_code.js 9647714523377');
    process.exit(1);
}

// Start authentication
generatePairingCode(phoneNumber);

// Handle graceful shutdown
process.on('SIGINT', () => {
    console.log('\n\n👋 Code generation cancelled.');
    process.exit(0);
});
