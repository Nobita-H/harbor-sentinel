#include <algorithm>
#include <vector>

#include <gazebo/common/Events.hh>
#include <gazebo/gazebo.hh>
#include <gazebo/physics/physics.hh>

namespace harbor {
class ShipPaths : public gazebo::WorldPlugin {
 public:
  void Load(gazebo::physics::WorldPtr world, sdf::ElementPtr config) override {
    duration_ = config->Get<double>("duration");
    for (auto spec = config->GetElement("ship"); spec;
         spec = spec->GetNextElement("ship")) {
      const auto name = spec->Get<std::string>("name");
      auto model = world->ModelByName(name);
      if (!model) {
        gzerr << "Missing ship model: " << name << '\n';
        return;
      }
      paths_.push_back({model, spec->Get<ignition::math::Vector3d>("start"),
                        spec->Get<ignition::math::Vector3d>("end"),
                        spec->Get<double>("yaw")});
    }
    start_time_ = world->SimTime().Double();
    connection_ = gazebo::event::Events::ConnectWorldUpdateBegin(
        [this](const gazebo::common::UpdateInfo& info) {
          const auto time = info.simTime.Double() - start_time_;
          const auto fraction = std::clamp(time / duration_, 0.0, 1.0);
          for (const auto& path : paths_) {
            const auto position = path.start + fraction * (path.end - path.start);
            path.model->SetWorldPose(ignition::math::Pose3d(
                position, ignition::math::Quaterniond(0.0, 0.0, path.yaw)));
          }
        });
  }

 private:
  struct Path {
    gazebo::physics::ModelPtr model;
    ignition::math::Vector3d start;
    ignition::math::Vector3d end;
    double yaw;
  };
  double duration_ = 1.0;
  double start_time_ = 0.0;
  std::vector<Path> paths_;
  gazebo::event::ConnectionPtr connection_;
};
GZ_REGISTER_WORLD_PLUGIN(ShipPaths)
}  // namespace harbor
