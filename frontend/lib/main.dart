import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:flutter/foundation.dart' show kIsWeb;

import 'package:http/http.dart' as http;
import 'dart:convert';

void main() {
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});
  @override
  Widget build(BuildContext context) {
    return MaterialApp(home: OCRScreen());
  }
}

class OCRScreen extends StatefulWidget {
  @override
  // ignore: library_private_types_in_public_api
  _OCRScreenState createState() => _OCRScreenState();
}

class _OCRScreenState extends State<OCRScreen> {
  File? _image;
  String _output = '';

  Future<void> _pickImage() async {
    final pickedFile = await ImagePicker().pickImage(
      source: ImageSource.camera,
    );
    if (pickedFile == null) return;

    setState(() {
      _image = File(pickedFile.path);
      _output = 'Processing...';
    });

    final request = http.MultipartRequest(
      'POST',
      Uri.parse(
        'http://192.168.0.192:5000/analyze',
      ), // ✅ Important: 10.0.2.2 = host PC from Android emulator
    );
    request.files.add(await http.MultipartFile.fromPath('file', _image!.path));

    final response = await request.send();
    final respStr = await response.stream.bytesToString();
    print(respStr);
    final data = jsonDecode(respStr);

    setState(() {
      _output = data['raw_output'] ?? 'No text found';
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Medicine Strip OCR')),
      body: Center(
        child: SingleChildScrollView(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              _image != null
                  ? kIsWeb
                      ? const Text('Image preview not supported on Web')
                      : Image.file(_image!, height: 200)
                  : const Text('No image selected'),
              const SizedBox(height: 20),
              ElevatedButton(
                onPressed: _pickImage,
                child: const Text('Capture Medicine Strip'),
              ),
              const SizedBox(height: 20),
              Text('Result:', style: TextStyle(fontWeight: FontWeight.bold)),
              Text(_output, textAlign: TextAlign.center),
            ],
          ),
        ),
      ),
    );
  }
}
