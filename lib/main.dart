import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_storage/firebase_storage.dart';
import 'package:file_picker/file_picker.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:animated_text_kit/animated_text_kit.dart';
import 'package:avatar_glow/avatar_glow.dart';
import 'dart:ui';
import 'dart:math';
import 'login_screen.dart';
import 'particles.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(
    options: const FirebaseOptions(
      apiKey: "AIzaSyBZZfYj58YcZSxOe7-4CWM-1stBP5xYPRU",
      authDomain: "pandora-builderthon.firebaseapp.com",
      projectId: "pandora-builderthon",
      storageBucket: "pandora-builderthon.firebasestorage.app",
      messagingSenderId: "318905709732",
      appId: "1:318905709732:web:b3a0f7cb359e6e563a2231",
      measurementId: "G-Y8P8N9P985",
    ),
  );
  runApp(const EchoesOfPandoraApp());
}

class EchoesOfPandoraApp extends StatelessWidget {
  const EchoesOfPandoraApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Echoes of Pandora',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        brightness: Brightness.dark,
        scaffoldBackgroundColor: const Color(0xFF02101F),
        fontFamily: 'Inter',
      ),
      home: StreamBuilder<User?>(
        stream: FirebaseAuth.instance.authStateChanges(),
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const Scaffold(body: Center(child: CircularProgressIndicator(color: Color(0xFF00FFD1))));
          }
          if (snapshot.hasData) {
            return const ChatScreen();
          }
          return const LoginScreen();
        },
      ),
    );
  }
}

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key});

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> with SingleTickerProviderStateMixin {
  final TextEditingController _textController = TextEditingController();
  DateTime _chatSessionStart = DateTime.now();
  String? _uploadedFileUrl;
  String? _selectedFileName;
  bool _isUploading = false;
  final ScrollController _scrollController = ScrollController();
  late AnimationController _pulseController;

  // Advanced Features State
  String _selectedRole = 'Environmental Guardian';
  String _selectedRegion = 'Global Network';
  bool _isEmergency = false;

  final List<String> _roles = ['Environmental Guardian', 'Marine Researcher', 'Community Healer'];
  final List<String> _regions = ['Global Network', 'Awa Reef', 'Emerald Canopy', 'Hallelujah Mountains'];

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 2),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _pulseController.dispose();
    super.dispose();
  }

  void _clearChat() {
    setState(() {
      _chatSessionStart = DateTime.now();
    });
  }

  Future<void> _pickAndUploadFile() async {
    try {
      FilePickerResult? result = await FilePicker.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['pdf', 'docx', 'txt', 'csv'],
        withData: true,
      );

      if (result != null && result.files.isNotEmpty) {
        final file = result.files.first;
        if (file.bytes != null) {
          setState(() {
            _isUploading = true;
            _selectedFileName = file.name;
          });
          final storageRef = FirebaseStorage.instance
              .ref()
              .child('attachments/${DateTime.now().millisecondsSinceEpoch}_${file.name}');
          final uploadTask = storageRef.putData(file.bytes!);
          final snapshot = await uploadTask;
          final downloadUrl = await snapshot.ref.getDownloadURL();
          setState(() {
            _uploadedFileUrl = downloadUrl;
            _isUploading = false;
          });
        }
      }
    } catch (e) {
      setState(() {
        _isUploading = false;
        _selectedFileName = null;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed to upload file: $e'), backgroundColor: Colors.red),
      );
    }
  }

  Future<void> _sendMessage() async {
    final prompt = _textController.text.trim();
    if (prompt.isEmpty && _uploadedFileUrl == null) return;

    _textController.clear();
    final fileUrl = _uploadedFileUrl;
    
    setState(() {
      _uploadedFileUrl = null;
      _selectedFileName = null;
    });

    await FirebaseFirestore.instance.collection('requests').add({
      'prompt': prompt,
      'file_url': fileUrl ?? '',
      'status': 'pending',
      'answer': '',
      'confidence_score': '',
      'sources': [],
      'role': _selectedRole,
      'region': _selectedRegion,
      'is_emergency': _isEmergency,
      'timestamp': FieldValue.serverTimestamp(),
    });
    
    Future.delayed(const Duration(milliseconds: 300), () {
        if(_scrollController.hasClients){
             _scrollController.animateTo(
                _scrollController.position.maxScrollExtent,
                duration: const Duration(milliseconds: 300),
                curve: Curves.easeOut,
            );
        }
    });
  }

  void _showEvidenceDetails(Map<String, dynamic> source) {
    showDialog(
      context: context,
      builder: (context) {
        return BackdropFilter(
          filter: ImageFilter.blur(sigmaX: 10, sigmaY: 10),
          child: Dialog(
            backgroundColor: const Color(0xFF041C32).withOpacity(0.8),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(24),
              side: BorderSide(color: const Color(0xFF00FFD1).withOpacity(0.5)),
            ),
            child: Padding(
              padding: const EdgeInsets.all(24.0),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.menu_book_rounded, color: Color(0xFF00FFD1), size: 30),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Text(
                          source['source'] ?? 'Unknown Document',
                          style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold, color: Colors.white),
                        ),
                      ),
                    ],
                  ),
                  const Divider(color: Color(0xFF00FFD1), height: 30),
                  Text("PAGE / SECTION: ${source['page'] ?? 'N/A'}", style: const TextStyle(color: Color(0xFF00FFD1), fontWeight: FontWeight.bold)),
                  const SizedBox(height: 16),
                  const Text("EXCERPT:", style: TextStyle(color: Colors.white54, fontSize: 12)),
                  const SizedBox(height: 8),
                  Text(
                    '"${source['excerpt'] ?? ''}"',
                    style: const TextStyle(fontStyle: FontStyle.italic, color: Colors.white, fontSize: 16, height: 1.5),
                  ),
                  const SizedBox(height: 24),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        "RELEVANCE: ${source['relevance'] ?? '0.0'}",
                        style: const TextStyle(color: Colors.greenAccent, fontWeight: FontWeight.bold),
                      ),
                      TextButton(
                        onPressed: () => Navigator.pop(context),
                        child: const Text("CLOSE", style: TextStyle(color: Color(0xFF00FFD1))),
                      )
                    ],
                  )
                ],
              ),
            ),
          ),
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final bgColor = _isEmergency ? const Color(0xFF3A0A0A) : const Color(0xFF041C32);
    final accentColor = _isEmergency ? Colors.redAccent : const Color(0xFF00FFD1);

    return RepaintBoundary(
      child: Stack(
        fit: StackFit.expand,
        children: [
          Image.asset(
            'lib/ASSIST/pandora_bg_1785909996949.png',
            fit: BoxFit.cover,
            errorBuilder: (context, error, stackTrace) => Container(color: const Color(0xFF02101F)),
          ),
          Container(
            color: const Color(0xFF02101F).withOpacity(0.85),
          ),
          const BioluminescentParticles(),
          Scaffold(
          backgroundColor: Colors.transparent,
          extendBodyBehindAppBar: true,
          appBar: AppBar(
            backgroundColor: Colors.transparent,
            elevation: 0,
            flexibleSpace: ClipRect(
              child: BackdropFilter(
                filter: ImageFilter.blur(sigmaX: 10.0, sigmaY: 10.0),
                child: Container(
                  decoration: BoxDecoration(
                    color: bgColor.withOpacity(0.5),
                    border: Border(
                      bottom: BorderSide(
                        color: accentColor.withOpacity(0.2),
                        width: 1,
                      ),
                    ),
                  ),
                ),
              ),
            ),
            title: Row(
              children: [
                AnimatedBuilder(
                  animation: _pulseController,
                  builder: (context, child) {
                    return RepaintBoundary(
                      child: Container(
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          boxShadow: [
                            BoxShadow(
                              color: accentColor.withOpacity(0.5 * _pulseController.value),
                              blurRadius: 10,
                              spreadRadius: 2,
                            ),
                          ],
                        ),
                        child: child,
                      ),
                    );
                  },
                  child: Icon(Icons.spa_rounded, color: accentColor),
                ),
                const SizedBox(width: 12),
                const Text(
                  'Echoes of Pandora',
                  style: TextStyle(color: Colors.white, fontWeight: FontWeight.w800, letterSpacing: 2, fontSize: 22),
                ),
              ],
            ),
            centerTitle: true,
            actions: [
              IconButton(
                icon: Icon(Icons.logout_rounded, color: accentColor),
                tooltip: 'Disconnect Link',
                onPressed: () => FirebaseAuth.instance.signOut(),
              ),
              Padding(
                padding: const EdgeInsets.only(right: 16.0),
                child: IconButton(
                  icon: Icon(Icons.cleaning_services_rounded, color: accentColor),
                  tooltip: 'Clear Chat',
                  onPressed: _clearChat,
                ),
              ),
            ],
          ),
          body: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 900),
              child: Stack(
                children: [
                  RepaintBoundary(
                    child: Stack(
                      children: [
                        Positioned(
                          top: 150,
                          left: -100,
                          child: Container(
                            width: 300,
                            height: 300,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              gradient: RadialGradient(
                                colors: [accentColor.withOpacity(0.2), Colors.transparent],
                                stops: const [0.1, 1.0],
                              ),
                            ),
                          ),
                        ),
                        Positioned(
                          bottom: 200,
                          right: -100,
                          child: Container(
                            width: 350,
                            height: 350,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              gradient: RadialGradient(
                                colors: [const Color(0xFFB92B27).withOpacity(0.15), Colors.transparent],
                                stops: const [0.1, 1.0],
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  Column(
                    children: [
                      const SizedBox(height: 100), // Spacing for the transparent AppBar
                      _buildAdvancedMetadataBar(accentColor),
                      Expanded(
                        child: RepaintBoundary(
                          child: StreamBuilder<QuerySnapshot>(
                        stream: FirebaseFirestore.instance
                            .collection('requests')
                            .where('timestamp', isGreaterThanOrEqualTo: _chatSessionStart)
                            .orderBy('timestamp')
                            .snapshots(),
                        builder: (context, snapshot) {
                          if (snapshot.hasError) {
                            return Center(child: Text('Error: ${snapshot.error}', style: const TextStyle(color: Colors.red)));
                          }
                          if (snapshot.connectionState == ConnectionState.waiting) {
                            return Center(
                              child: AvatarGlow(
                                glowColor: accentColor,
                                duration: const Duration(milliseconds: 1500),
                                repeat: true,
                                child: Container(
                                  width: 60,
                                  height: 60,
                                  decoration: BoxDecoration(
                                    color: accentColor.withOpacity(0.1),
                                    shape: BoxShape.circle,
                                    border: Border.all(color: accentColor.withOpacity(0.5), width: 2),
                                  ),
                                  child: Icon(Icons.spa_rounded, color: accentColor, size: 30),
                                ),
                              ),
                            );
                          }
                          final docs = snapshot.data?.docs ?? [];
                          if (docs.isEmpty) {
                            return _buildEmptyState(accentColor);
                          }
                          return ListView.builder(
                            controller: _scrollController,
                            padding: const EdgeInsets.only(top: 140, left: 16, right: 16, bottom: 20),
                            itemCount: docs.length,
                            itemBuilder: (context, index) {
                              final data = docs[index].data() as Map<String, dynamic>;
                              return _buildChatMessage(data, accentColor);
                            },
                          );
                        },
                      ),
                    ),
                  ),
                    _buildFloatingInputArea(accentColor),
                    const SizedBox(height: 24),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
      ],
    ),
  );
}

  Widget _buildAdvancedMetadataBar(Color accentColor) {
    return Align(
      alignment: Alignment.topCenter,
      child: Padding(
        padding: const EdgeInsets.only(top: 16, bottom: 24),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(40),
          child: BackdropFilter(
            filter: ImageFilter.blur(sigmaX: 10, sigmaY: 10),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
              decoration: BoxDecoration(
                color: Colors.black.withOpacity(0.2),
                borderRadius: BorderRadius.circular(40),
                border: Border.all(color: accentColor.withOpacity(0.15)),
              ),
              child: SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Wrap(
                  alignment: WrapAlignment.center,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  spacing: 12.0,
                  children: [
          Wrap(
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 16.0,
            runSpacing: 8.0,
            children: [
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.person, color: Colors.white54, size: 16),
                  const SizedBox(width: 8),
                  DropdownButton<String>(
                    value: _selectedRole,
                    dropdownColor: const Color(0xFF041C32),
                    underline: const SizedBox(),
                    icon: const Icon(Icons.arrow_drop_down, color: Colors.white54),
                    style: const TextStyle(color: Colors.white, fontSize: 13),
                    onChanged: (String? newValue) {
                      setState(() => _selectedRole = newValue!);
                    },
                    items: _roles.map<DropdownMenuItem<String>>((String value) {
                      return DropdownMenuItem<String>(value: value, child: Text(value));
                    }).toList(),
                  ),
                ],
              ),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.public, color: Colors.white54, size: 16),
                  const SizedBox(width: 8),
                  DropdownButton<String>(
                    value: _selectedRegion,
                    dropdownColor: const Color(0xFF041C32),
                    underline: const SizedBox(),
                    icon: const Icon(Icons.arrow_drop_down, color: Colors.white54),
                    style: const TextStyle(color: Colors.white, fontSize: 13),
                    onChanged: (String? newValue) {
                      setState(() => _selectedRegion = newValue!);
                    },
                    items: _regions.map<DropdownMenuItem<String>>((String value) {
                      return DropdownMenuItem<String>(value: value, child: Text(value));
                    }).toList(),
                  ),
                ],
              ),
            ],
          ),
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.warning_amber_rounded, color: Colors.redAccent, size: 16),
              const SizedBox(width: 8),
              const Text("Emergency Mode", style: TextStyle(color: Colors.white70, fontSize: 13, fontWeight: FontWeight.bold)),
              Switch(
                value: _isEmergency,
                activeColor: Colors.redAccent,
                onChanged: (value) {
                  setState(() => _isEmergency = value);
                },
              ),
            ],
          ),
        ],
      ),
    ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildEmptyState(Color accentColor) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          AnimatedBuilder(
            animation: _pulseController,
            builder: (context, child) {
              return Transform.translate(
                offset: Offset(0, sin(_pulseController.value * 2 * pi) * 8),
                child: Container(
                  padding: const EdgeInsets.all(30),
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: accentColor.withOpacity(0.05),
                    boxShadow: [
                      BoxShadow(
                        color: accentColor.withOpacity(0.2 * _pulseController.value),
                        blurRadius: 30,
                        spreadRadius: 10,
                      ),
                    ],
                    border: Border.all(color: accentColor.withOpacity(0.3), width: 2),
                  ),
                  child: child,
                ),
              );
            },
            child: Icon(Icons.spa_rounded, size: 80, color: accentColor),
          ),
          const SizedBox(height: 30),
          const Text(
            "Welcome Guardian",
            style: TextStyle(
              color: Colors.white,
              fontSize: 22,
              fontWeight: FontWeight.w600,
              letterSpacing: 1.5,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            "Upload a field report or ask a question\nto consult the network.",
            textAlign: TextAlign.center,
            style: TextStyle(color: Colors.white.withOpacity(0.6), fontSize: 16, height: 1.5),
          ),
        ],
      ),
    );
  }

  Widget _buildChatMessage(Map<String, dynamic> data, Color themeAccentColor) {
    final prompt = data['prompt'] ?? '';
    final status = data['status'] ?? 'pending';
    final answer = data['answer'] ?? '';
    final confidenceScore = data['confidence_score'] ?? '';
    final sources = data['sources'] ?? [];
    final fileUrl = data['file_url'] ?? '';

    bool isRefusal = answer == "The available Pandora knowledge base does not contain sufficient evidence to answer this question.";
    final accentColor = isRefusal ? Colors.redAccent : themeAccentColor;

    return Padding(
      padding: const EdgeInsets.only(bottom: 24.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // User Message - Guardian Uplink
          if (prompt.isNotEmpty || fileUrl.isNotEmpty)
            Container(
              width: double.infinity,
              decoration: BoxDecoration(
                border: Border(left: BorderSide(color: themeAccentColor, width: 4)),
                color: Colors.black.withOpacity(0.3),
              ),
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(Icons.radar, color: themeAccentColor, size: 16),
                      const SizedBox(width: 8),
                      Text(
                        "GUARDIAN UPLINK",
                        style: TextStyle(color: themeAccentColor, fontSize: 12, letterSpacing: 2, fontWeight: FontWeight.bold),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  if (prompt.isNotEmpty)
                    Text(prompt, style: const TextStyle(color: Colors.white, fontSize: 16, height: 1.4)),
                  if (fileUrl.isNotEmpty) ...[
                    if (prompt.isNotEmpty) const SizedBox(height: 12),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                      decoration: BoxDecoration(
                        color: const Color(0xFF041C32).withOpacity(0.5),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(Icons.attachment_rounded, size: 18, color: themeAccentColor),
                          const SizedBox(width: 8),
                          Text("Document Attached", style: TextStyle(color: themeAccentColor, fontWeight: FontWeight.bold)),
                        ],
                      ),
                    )
                  ]
                ],
              ),
            ),
          
          // System Response - Network Log
          Container(
            width: double.infinity,
            margin: const EdgeInsets.only(top: 2),
            decoration: BoxDecoration(
              border: Border(left: BorderSide(color: accentColor, width: 4)),
              color: const Color(0xFF041C32).withOpacity(0.7),
            ),
            padding: const EdgeInsets.all(16),
            child: status == 'pending'
                ? Row(
                    children: [
                      AvatarGlow(
                        glowColor: accentColor,
                        duration: const Duration(milliseconds: 1500),
                        repeat: true,
                        child: Container(
                          width: 16,
                          height: 16,
                          decoration: BoxDecoration(color: accentColor, shape: BoxShape.circle),
                        ),
                      ),
                      const SizedBox(width: 16),
                      Text(
                        "PROCESSING NETWORK DATA...",
                        style: TextStyle(color: accentColor, fontStyle: FontStyle.italic, fontSize: 14, letterSpacing: 1.5),
                      ),
                    ],
                  )
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Row(
                            children: [
                              Icon(Icons.memory, color: accentColor, size: 16),
                              const SizedBox(width: 8),
                              Text(
                                isRefusal ? "NETWORK ERROR" : "NETWORK LOG",
                                style: TextStyle(color: accentColor, fontSize: 12, letterSpacing: 2, fontWeight: FontWeight.bold),
                              ),
                            ],
                          ),
                          if (confidenceScore.toString().isNotEmpty && !isRefusal)
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                              decoration: BoxDecoration(
                                color: accentColor.withOpacity(0.1),
                                borderRadius: BorderRadius.circular(4),
                                border: Border.all(color: accentColor.withOpacity(0.3)),
                              ),
                              child: Text(
                                "CONFIDENCE: $confidenceScore",
                                style: TextStyle(color: accentColor, fontSize: 10, fontWeight: FontWeight.bold, letterSpacing: 1),
                              ),
                            ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      isRefusal
                          ? Text(
                              answer,
                              style: const TextStyle(color: Colors.redAccent, fontSize: 16, height: 1.5, fontWeight: FontWeight.bold),
                            )
                          : AnimatedTextKit(
                              animatedTexts: [
                                TypewriterAnimatedText(
                                  answer,
                                  textStyle: const TextStyle(color: Colors.white, fontSize: 16, height: 1.5),
                                  speed: const Duration(milliseconds: 30),
                                ),
                              ],
                              isRepeatingAnimation: false,
                              displayFullTextOnTap: true,
                            ),
                      if (sources != null && (sources is List) && sources.isNotEmpty) ...[
                        const SizedBox(height: 24),
                        Row(
                          children: [
                            Icon(Icons.library_books_rounded, size: 16, color: accentColor),
                            const SizedBox(width: 8),
                            Text(
                              "EVIDENCE TRACE:",
                              style: TextStyle(color: accentColor, fontSize: 12, fontWeight: FontWeight.bold, letterSpacing: 2),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                        SizedBox(
                          height: 160,
                          child: ListView.builder(
                            scrollDirection: Axis.horizontal,
                            itemCount: sources.length,
                            itemBuilder: (context, index) {
                              final source = sources[index] as Map<String, dynamic>;
                              return _buildEvidenceCard(source, accentColor);
                            },
                          ),
                        ),
                      ]
                    ],
                  ),
          ),
        ],
      ),
    );
  }

  Widget _buildEvidenceCard(Map<String, dynamic> source, Color accentColor) {
    return InkWell(
      onTap: () => _showEvidenceDetails(source),
      borderRadius: BorderRadius.circular(16),
      child: Container(
        width: 280,
        margin: const EdgeInsets.only(right: 16),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: const Color(0xFF02101F).withOpacity(0.8),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: accentColor.withOpacity(0.2)),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.3),
              blurRadius: 10,
              offset: const Offset(0, 5),
            )
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            RichText(
              text: TextSpan(
                style: const TextStyle(fontSize: 14, color: Colors.white70, height: 1.4),
                children: [
                  const TextSpan(text: "Source: ", style: TextStyle(fontWeight: FontWeight.bold, color: Colors.white)),
                  TextSpan(text: "${source['source'] ?? 'Unknown'}\n", style: TextStyle(color: accentColor, decoration: TextDecoration.underline)),
                  const TextSpan(text: "Page/Section: ", style: TextStyle(fontWeight: FontWeight.bold, color: Colors.white)),
                  TextSpan(text: "${source['page'] ?? 'N/A'}\n\n"),
                  const TextSpan(text: "Excerpt: ", style: TextStyle(fontWeight: FontWeight.bold, color: Colors.white)),
                  TextSpan(
                    text: '"${source['excerpt'] ?? ''}"\n\n',
                    style: const TextStyle(fontStyle: FontStyle.italic),
                  ),
                  const TextSpan(text: "Relevance Score: ", style: TextStyle(fontWeight: FontWeight.bold, color: Colors.white)),
                  TextSpan(
                    text: "${source['relevance'] ?? '0.0'}",
                    style: const TextStyle(color: Colors.greenAccent, fontWeight: FontWeight.bold),
                  ),
                ],
              ),
              maxLines: 4,
              overflow: TextOverflow.ellipsis,
            ),
            const Spacer(),
            Row(
              mainAxisAlignment: MainAxisAlignment.end,
              children: [
                Text("CLICK FOR DETAILS", style: TextStyle(fontSize: 10, color: accentColor.withOpacity(0.7), fontWeight: FontWeight.bold)),
              ],
            )
          ],
        ),
      ),
    );
  }

  Widget _buildFloatingInputArea(Color accentColor) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24.0),
      child: Container(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(30),
          boxShadow: [
            BoxShadow(color: accentColor.withOpacity(0.1), blurRadius: 20, offset: const Offset(0, 5)),
          ],
        ),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(30),
          child: BackdropFilter(
            filter: ImageFilter.blur(sigmaX: 10, sigmaY: 10),
            child: AnimatedBuilder(
            animation: _pulseController,
            builder: (context, child) {
              final glowIntensity = (sin(_pulseController.value * 2 * pi) + 1) / 2; // 0.0 to 1.0
              return Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
                decoration: BoxDecoration(
                  color: const Color(0xFF041C32).withOpacity(0.7),
                  border: Border.all(
                    color: accentColor.withOpacity(0.2 + (0.3 * glowIntensity)),
                    width: 1.0,
                  ),
                  borderRadius: BorderRadius.circular(30),
                  boxShadow: [
                    BoxShadow(
                      color: accentColor.withOpacity(0.1 + (0.2 * glowIntensity)),
                      blurRadius: 15 + (10 * glowIntensity),
                      spreadRadius: 2 * glowIntensity,
                    ),
                  ],
                ),
                child: child,
              );
            },
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (_isUploading)
                  Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 20.0, vertical: 8.0),
                      child: LinearProgressIndicator(color: accentColor),
                    ),
                  if (_selectedFileName != null && !_isUploading)
                    Padding(
                      padding: const EdgeInsets.only(left: 20.0, right: 10.0, top: 4.0, bottom: 4.0),
                      child: Row(
                        children: [
                          Icon(Icons.insert_drive_file_rounded, color: accentColor, size: 16),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              _selectedFileName!,
                              style: TextStyle(color: accentColor),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                          IconButton(
                            icon: const Icon(Icons.cancel, color: Colors.redAccent, size: 20),
                            onPressed: () {
                              setState(() {
                                _selectedFileName = null;
                                _uploadedFileUrl = null;
                              });
                            },
                          )
                        ],
                      ),
                    ),
                  Row(
                    children: [
                      Container(
                        margin: const EdgeInsets.only(left: 8),
                        decoration: BoxDecoration(
                          color: accentColor.withOpacity(0.1),
                          shape: BoxShape.circle,
                        ),
                        child: IconButton(
                          icon: Icon(Icons.attach_file_rounded, color: accentColor),
                          tooltip: 'Attach File',
                          onPressed: _isUploading ? null : _pickAndUploadFile,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: TextField(
                          controller: _textController,
                          style: const TextStyle(color: Colors.white, fontSize: 16),
                          decoration: InputDecoration(
                            hintText: 'Speak to the network...',
                            hintStyle: TextStyle(color: Colors.white.withOpacity(0.4)),
                            filled: false,
                            border: InputBorder.none,
                          ),
                          onSubmitted: (_) => _sendMessage(),
                        ),
                      ),
                      Container(
                        margin: const EdgeInsets.only(right: 4),
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            colors: [accentColor, _isEmergency ? Colors.orangeAccent : const Color(0xFF00B4D8)],
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                          ),
                          shape: BoxShape.circle,
                          boxShadow: [
                            BoxShadow(color: accentColor.withOpacity(0.4), blurRadius: 10, offset: const Offset(0, 2)),
                          ],
                        ),
                        child: IconButton(
                          icon: const Icon(Icons.send_rounded, color: Color(0xFF041C32)),
                          onPressed: (_isUploading || (_textController.text.isEmpty && _uploadedFileUrl == null))
                              ? null
                              : _sendMessage,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
