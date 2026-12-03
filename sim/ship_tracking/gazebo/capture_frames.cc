#include <cstdio>
#include <fstream>
#include <iomanip>
#include <sstream>

#include <gazebo/gazebo.hh>
#include <gazebo/rendering/Camera.hh>
#include <gazebo/sensors/CameraSensor.hh>

namespace harbor {
class CaptureFrames : public gazebo::SensorPlugin {
 public:
  void Load(gazebo::sensors::SensorPtr sensor, sdf::ElementPtr config) override {
    auto camera = std::dynamic_pointer_cast<gazebo::sensors::CameraSensor>(sensor);
    if (!camera) {
      gzerr << "CaptureFrames requires an RGB camera sensor\n";
      return;
    }
    directory_ = config->Get<std::string>("directory");
    connection_ = camera->Camera()->ConnectNewImageFrame(
        [this](const unsigned char* data, unsigned width, unsigned height,
               unsigned depth, const std::string& format) {
          if (depth != 3 || format != "R8G8B8") {
            gzerr << "CaptureFrames received unsupported format: " << format << '\n';
            return;
          }
          std::ostringstream filename;
          filename << directory_ << '/' << std::setw(6) << std::setfill('0')
                   << frame_++ << ".ppm";
          const auto final_path = filename.str();
          const auto pending = final_path + ".part";
          std::ofstream output(pending, std::ios::binary);
          output << "P6\n" << width << ' ' << height << "\n255\n";
          output.write(reinterpret_cast<const char*>(data), width * height * depth);
          output.close();
          if (!output || std::rename(pending.c_str(), final_path.c_str()) != 0) {
            gzerr << "Could not save camera frame: " << final_path << '\n';
          }
        });
    camera->SetActive(true);
  }

 private:
  std::string directory_;
  unsigned frame_ = 0;
  gazebo::event::ConnectionPtr connection_;
};
GZ_REGISTER_SENSOR_PLUGIN(CaptureFrames)
}  // namespace harbor
