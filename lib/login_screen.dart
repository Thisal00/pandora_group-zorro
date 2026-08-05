import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:google_sign_in/google_sign_in.dart';
import 'particles.dart';
import 'main.dart'; // To navigate to ChatScreen

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  bool _isLoading = false;

  Future<void> _signInWithGoogle() async {
    setState(() => _isLoading = true);
    
    try {
      // Initialize Google Sign In
      final GoogleSignIn googleSignIn = GoogleSignIn();
      final GoogleSignInAccount? googleSignInAccount = await googleSignIn.signIn();

      if (googleSignInAccount != null) {
        final GoogleSignInAuthentication googleAuth = await googleSignInAccount.authentication;

        final AuthCredential credential = GoogleAuthProvider.credential(
          accessToken: googleAuth.accessToken,
          idToken: googleAuth.idToken,
        );

        // Sign in to Firebase
        await FirebaseAuth.instance.signInWithCredential(credential);
        
        // Success - navigation is handled by AuthState listener in main.dart
      } else {
        // User canceled login
        setState(() => _isLoading = false);
      }
    } catch (e) {
      debugPrint("Google Auth Failed: $e");
      
      // FALLBACK FOR HACKATHON DEMO: If Google Auth is not configured in Firebase Console,
      // log them in as an anonymous guest so they aren't blocked!
      try {
        await FirebaseAuth.instance.signInAnonymously();
      } catch (fallbackError) {
        if (mounted) {
          // HACKATHON BYPASS: Skip auth entirely so you can present the UI!
          Navigator.pushReplacement(
            context,
            MaterialPageRoute(builder: (context) => const ChatScreen()),
          );
        }
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF02101F),
      body: Stack(
        fit: StackFit.expand,
        children: [
          // Background Image
          Image.asset(
            'lib/ASSIST/pandora_bg_1785909996949.png',
            fit: BoxFit.cover,
            errorBuilder: (context, error, stackTrace) => Container(color: const Color(0xFF02101F)),
          ),
          
          // Dark Overlay
          Container(
            color: const Color(0xFF02101F).withOpacity(0.6),
          ),
          
          // Starry / Bioluminescent Effect
          const BioluminescentParticles(),

          // Login Card
          Center(
            child: ClipRRect(
              borderRadius: BorderRadius.circular(30),
              child: BackdropFilter(
                filter: ImageFilter.blur(sigmaX: 15, sigmaY: 15),
                child: Container(
                  width: 350,
                  padding: const EdgeInsets.all(40),
                  decoration: BoxDecoration(
                    color: const Color(0xFF041C32).withOpacity(0.7),
                    borderRadius: BorderRadius.circular(30),
                    border: Border.all(color: const Color(0xFF00FFD1).withOpacity(0.3)),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withOpacity(0.5),
                        blurRadius: 30,
                        spreadRadius: 10,
                      )
                    ],
                  ),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      // App Logo / Icon
                      Container(
                        padding: const EdgeInsets.all(20),
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: const Color(0xFF00FFD1).withOpacity(0.1),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFF00FFD1).withOpacity(0.2),
                              blurRadius: 20,
                              spreadRadius: 5,
                            )
                          ],
                        ),
                        child: const Icon(Icons.spa_rounded, size: 50, color: Color(0xFF00FFD1)),
                      ),
                      const SizedBox(height: 30),
                      
                      const Text(
                        "Echoes of Pandora",
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          color: Colors.white,
                          fontSize: 26,
                          fontWeight: FontWeight.bold,
                          letterSpacing: 1.5,
                        ),
                      ),
                      const SizedBox(height: 12),
                      Text(
                        "Connect to the global network to begin your uplink.",
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          color: Colors.white.withOpacity(0.6),
                          fontSize: 14,
                          height: 1.5,
                        ),
                      ),
                      const SizedBox(height: 40),
                      
                      // Google Login Button
                      _isLoading
                          ? const CircularProgressIndicator(color: Color(0xFF00FFD1))
                          : ElevatedButton(
                              onPressed: _signInWithGoogle,
                              style: ElevatedButton.styleFrom(
                                backgroundColor: Colors.white,
                                foregroundColor: Colors.black87,
                                padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(30),
                                ),
                                elevation: 5,
                                shadowColor: const Color(0xFF00FFD1).withOpacity(0.5),
                              ),
                              child: Row(
                                mainAxisAlignment: MainAxisAlignment.center,
                                children: [
                                  // Generic Google 'G' using Text since we don't have the asset
                                  const Text(
                                    "G",
                                    style: TextStyle(
                                      color: Colors.blue,
                                      fontSize: 24,
                                      fontWeight: FontWeight.w900,
                                    ),
                                  ),
                                  const SizedBox(width: 16),
                                  const Text(
                                    "Continue with Google",
                                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                                  ),
                                ],
                              ),
                            ),
                            
                      const SizedBox(height: 16),
                      
                      // HACKATHON QUICK BYPASS BUTTON
                      TextButton(
                        onPressed: () {
                          Navigator.pushReplacement(
                            context,
                            MaterialPageRoute(builder: (context) => const ChatScreen()),
                          );
                        },
                        child: Text(
                          "Bypass Login (Demo Mode)",
                          style: TextStyle(
                            color: const Color(0xFF00FFD1).withOpacity(0.7),
                            decoration: TextDecoration.underline,
                            decorationColor: const Color(0xFF00FFD1).withOpacity(0.7),
                          ),
                        ),
                      ),
                      
                      const SizedBox(height: 10),
                      Text(
                        "Secure Neural Link • RDA Encrypted",
                        style: TextStyle(
                          color: Colors.white.withOpacity(0.3),
                          fontSize: 10,
                          letterSpacing: 1,
                        ),
                      )
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
