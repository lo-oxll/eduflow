/**
 * Message Command Handlers
 * Handle incoming WhatsApp messages and commands
 */

const logger = require('../utils/logger');
const axios = require('axios');

// Menu system
const MENUS = {
    main: `🎓 EduFlow Bot

1️⃣ Student Portal
2️⃣ Parent Portal
3️⃣ Teacher Portal
4️⃣ School Info
5️⃣ Contact Support

Reply with a number to continue`,

    student: `📚 Student Services

1️⃣ View Grades
2️⃣ Attendance Record
3️⃣ Assignments
4️⃣ Schedule
5️⃣ Performance Report

Reply with a number`,

    parent: `👨‍👩‍👧 Parent Dashboard

1️⃣ Child's Grades
2️⃣ Attendance
3️⃣ Teacher Messages
4️⃣ School Notifications

Reply with a number`
};

// User session storage (in production, use Redis)
const userSessions = new Map();

/**
 * Handle incoming WhatsApp message
 * @param {Object} socket - Baileys socket
 * @param {Object} message - Incoming message
 */
async function handleIncomingMessage(socket, message) {
    try {
        const from = message.key.remoteJid;
        const messageText = message.message?.conversation || 
                           message.message?.extendedTextMessage?.text || '';
        
        logger.info(`Received message from ${from}: ${messageText}`);

        // Get or create user session
        let session = userSessions.get(from);
        if (!session) {
            session = { state: 'idle', context: {} };
            userSessions.set(from, session);
        }

        // Handle based on session state
        if (session.state === 'idle') {
            await handleIdleState(socket, from, messageText);
        } else {
            await handleMenuNavigation(socket, from, messageText, session);
        }

    } catch (error) {
        logger.error('Error handling message:', error);
        await socket.sendMessage(message.key.remoteJid, { 
            text: '❌ An error occurred. Please try again.' 
        });
    }
}

/**
 * Handle messages when user is in idle state
 */
async function handleIdleState(socket, from, messageText) {
    const trimmedText = messageText.trim().toLowerCase();

    // Check for commands
    if (trimmedText === '/start' || trimmedText === 'start') {
        await sendWelcomeMessage(socket, from);
    } else if (trimmedText === '/help' || trimmedText === 'help') {
        await sendHelpMessage(socket, from);
    } else if (trimmedText.startsWith('/grades')) {
        await handleGradesCommand(socket, from, messageText);
    } else if (trimmedText.startsWith('/attendance')) {
        await handleAttendanceCommand(socket, from, messageText);
    } else {
        // Show main menu by default
        await showMainMenu(socket, from);
    }
}

/**
 * Handle menu navigation
 */
async function handleMenuNavigation(socket, from, messageText, session) {
    const response = messageText.trim();

    // Handle back command
    if (response.toLowerCase() === 'back' || response === '0') {
        session.state = 'idle';
        await showMainMenu(socket, from);
        return;
    }

    // Handle menu choices based on current state
    switch (session.state) {
        case 'main_menu':
            await handleMainMenuChoice(socket, from, response, session);
            break;
        case 'student_menu':
            await handleStudentMenuChoice(socket, from, response, session);
            break;
        case 'parent_menu':
            await handleParentMenuChoice(socket, from, response, session);
            break;
    }
}

/**
 * Send welcome message
 */
async function sendWelcomeMessage(socket, from) {
    const welcomeMessage = `🎓 *Welcome to EduFlow Bot!*

I'm your educational assistant. I can help you with:

✅ View grades and performance
✅ Check attendance records
✅ Receive school notifications
✅ Get assignment updates
✅ Contact support

Type /start to see the main menu or /help for assistance.`;

    await socket.sendMessage(from, { text: welcomeMessage });
    setTimeout(() => showMainMenu(socket, from), 1000);
}

/**
 * Show main menu
 */
async function showMainMenu(socket, from) {
    const session = userSessions.get(from);
    if (session) {
        session.state = 'idle';
    }
    
    await socket.sendMessage(from, { text: MENUS.main });
    
    if (session) {
        session.state = 'main_menu';
    }
}

/**
 * Handle main menu choices
 */
async function handleMainMenuChoice(socket, from, choice, session) {
    switch (choice) {
        case '1':
            await socket.sendMessage(from, { text: MENUS.student });
            session.state = 'student_menu';
            break;
        case '2':
            await socket.sendMessage(from, { text: MENUS.parent });
            session.state = 'parent_menu';
            break;
        case '3':
            await socket.sendMessage(from, { 
                text: '👨‍🏫 *Teacher Portal*\n\nPlease contact your school administrator for teacher access credentials.' 
            });
            session.state = 'idle';
            break;
        case '4':
            await socket.sendMessage(from, { 
                text: '🏫 *School Information*\n\nEduFlow is a comprehensive educational management platform serving multiple schools with advanced analytics and communication tools.' 
            });
            session.state = 'idle';
            break;
        case '5':
            await socket.sendMessage(from, { 
                text: '📞 *Contact Support*\n\nEmail: support@eduflo.com\nPhone: +964 XXX XXX XXXX\nHours: 9 AM - 5 PM (Sun-Thu)' 
            });
            session.state = 'idle';
            break;
        default:
            await socket.sendMessage(from, { text: '❌ Invalid option. Please choose 1-5.' });
            break;
    }
}

/**
 * Handle student menu choices
 */
async function handleStudentMenuChoice(socket, from, choice, session) {
    // Mock responses - integrate with EduFlow API in production
    switch (choice) {
        case '1':
            await socket.sendMessage(from, { 
                text: '📊 *Your Grades*\n\nMathematics: 85/100\nScience: 88/100\nEnglish: 82/100\n\nKeep up the good work!' 
            });
            break;
        case '2':
            await socket.sendMessage(from, { 
                text: '📅 *Attendance Record*\n\nPresent: 95 days\nAbsent: 3 days\nLate: 2 days\n\nAttendance Rate: 97%' 
            });
            break;
        case '3':
            await socket.sendMessage(from, { 
                text: '📝 *Assignments*\n\n• Math Homework (Due: Tomorrow)\n• Science Project (Due: Next Week)\n• English Essay (Due: In 2 days)' 
            });
            break;
        case '4':
            await socket.sendMessage(from, { 
                text: '📋 *Class Schedule*\n\nSunday: Math, Science, English\nMonday: Science, History, Art\nTuesday: Math, PE, Music' 
            });
            break;
        case '5':
            await socket.sendMessage(from, { 
                text: '📈 *Performance Report*\n\nOverall Average: 85%\nClass Rank: 5/30\nTrend: ⬆️ Improving\n\nGreat progress!' 
            });
            break;
        default:
            await socket.sendMessage(from, { text: '❌ Invalid option. Please choose 1-5 or type "back" to return.' });
            break;
    }
    
    session.state = 'idle';
}

/**
 * Handle parent menu choices
 */
async function handleParentMenuChoice(socket, from, choice, session) {
    // Mock responses - integrate with EduFlow API in production
    switch (choice) {
        case '1':
            await socket.sendMessage(from, { 
                text: `📊 *Child's Grades*

Recent grades for your child:
• Mathematics: 85/100
• Science: 88/100
• English: 82/100` 
            });
            break;
        case '2':
            await socket.sendMessage(from, { 
                text: '📅 *Child\'s Attendance*\n\nYour child attended 95 out of 98 school days.\nAttendance Rate: 97%' 
            });
            break;
        case '3':
            await socket.sendMessage(from, { 
                text: '💬 *Teacher Messages*\n\nNo new messages from teachers.' 
            });
            break;
        case '4':
            await socket.sendMessage(from, { 
                text: '📢 *School Notifications*\n\n• Parent-Teacher meeting scheduled for next week\n• School closed on public holiday' 
            });
            break;
        default:
            await socket.sendMessage(from, { text: '❌ Invalid option. Please choose 1-4 or type "back" to return.' });
            break;
    }
    
    session.state = 'idle';
}

/**
 * Handle /grades command
 */
async function handleGradesCommand(socket, from, fullMessage) {
    // Extract student ID if provided
    const parts = fullMessage.split(' ');
    const studentId = parts.length > 1 ? parts[1] : null;

    if (!studentId) {
        await socket.sendMessage(from, { 
            text: '📊 *Grades Lookup*\n\nPlease provide your student ID:\nExample: /grades STD-12345' 
        });
        return;
    }

    // TODO: Fetch grades from EduFlow API
    await socket.sendMessage(from, { 
        text: `Fetching grades for student ID: ${studentId}...\n\n(This feature requires API integration)` 
    });
}

/**
 * Handle /attendance command
 */
async function handleAttendanceCommand(socket, from, fullMessage) {
    // Similar implementation as grades
    await socket.sendMessage(from, { 
        text: '📅 *Attendance Record*\n\nPlease provide your student ID or check your last attendance record.' 
    });
}

/**
 * Send help message
 */
async function sendHelpMessage(socket, from) {
    const helpMessage = `ℹ️ *EduFlow Bot Help*

Available Commands:

/start - Show main menu
/help - Show this help message
/grades [ID] - Check grades
/attendance - Check attendance
/back - Return to previous menu

For support, contact:\nsupport@eduflo.com`;

    await socket.sendMessage(from, { text: helpMessage });
}

module.exports = {
    handleIncomingMessage,
    MENUS,
    userSessions
};
