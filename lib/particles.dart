import 'dart:math';
import 'package:flutter/material.dart';

class BioluminescentParticles extends StatefulWidget {
  const BioluminescentParticles({super.key});

  @override
  State<BioluminescentParticles> createState() => _BioluminescentParticlesState();
}

class _BioluminescentParticlesState extends State<BioluminescentParticles> with SingleTickerProviderStateMixin {
  late AnimationController _controller;
  final Random _random = Random();
  final List<_Particle> _particles = [];

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 15),
    )..repeat();
    
    // Generate initial particles (Woodsprites)
    for (int i = 0; i < 40; i++) {
      _particles.add(_Particle(
        x: _random.nextDouble(),
        y: _random.nextDouble(),
        speed: _random.nextDouble() * 0.3 + 0.1,
        size: _random.nextDouble() * 3 + 1,
        opacity: _random.nextDouble() * 0.5 + 0.2,
        pulseOffset: _random.nextDouble() * pi * 2,
      ));
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, child) {
        return CustomPaint(
          size: Size.infinite,
          painter: _ParticlePainter(_particles, _controller.value),
        );
      },
    );
  }
}

class _Particle {
  double x;
  double y;
  double speed;
  double size;
  double opacity;
  double pulseOffset;

  _Particle({
    required this.x,
    required this.y,
    required this.speed,
    required this.size,
    required this.opacity,
    required this.pulseOffset,
  });
}

class _ParticlePainter extends CustomPainter {
  final List<_Particle> particles;
  final double animationValue;

  _ParticlePainter(this.particles, this.animationValue);

  @override
  void paint(Canvas canvas, Size size) {
    for (var particle in particles) {
      // Move particle upwards slowly
      double currentY = (particle.y - (animationValue * particle.speed)) % 1.0;
      if (currentY < 0) currentY += 1.0;
      
      // Horizontal drift (swaying effect)
      double currentX = particle.x + sin((animationValue * pi * 8) + particle.pulseOffset) * 0.02;
      
      // Calculate pulsating opacity
      double currentOpacity = particle.opacity + (sin((animationValue * pi * 16) + particle.pulseOffset) * 0.3);
      currentOpacity = currentOpacity.clamp(0.0, 1.0);

      final paint = Paint()
        ..color = const Color(0xFF00FFD1).withOpacity(currentOpacity)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 3);

      // Draw glowing aura
      canvas.drawCircle(
        Offset(currentX * size.width, currentY * size.height),
        particle.size * 2,
        Paint()..color = const Color(0xFF00FFD1).withOpacity(currentOpacity * 0.2)..maskFilter = const MaskFilter.blur(BlurStyle.normal, 5),
      );

      // Draw bright core
      canvas.drawCircle(
        Offset(currentX * size.width, currentY * size.height),
        particle.size,
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _ParticlePainter oldDelegate) => true;
}
