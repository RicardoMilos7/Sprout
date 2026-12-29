//! Written for this comparison from the numbers in Sprout's own benchmarks; nothing is copied from another project.
//! sprout-compare-bevy SCENE FRAMES OUT [PICTURE]
use bevy::camera::{Hdr, RenderTarget, ShadowLodOrigin};
use bevy::core_pipeline::tonemapping::Tonemapping;
use bevy::light::{CascadeShadowConfigBuilder, DirectionalLightShadowMap, PointLightShadowMap};
use bevy::pbr::{ScreenSpaceAmbientOcclusion, ScreenSpaceAmbientOcclusionQualityLevel};
use bevy::post_process::bloom::Bloom;
use bevy::prelude::*;
use bevy::render::render_resource::TextureFormat;
use bevy::render::view::screenshot::{Screenshot, save_to_disk};
use bevy::window::{PresentMode, WindowResolution};
use bevy::winit::WinitSettings;
use std::time::{Duration, Instant};

#[derive(Resource)]
struct Run {
    frames: usize,
    out: String,
    picture: Option<String>,
    view: Handle<Image>,
    started: Instant,
    last: Instant,
    turn: usize,
    times: Vec<u128>,
    ending: usize,
}
#[derive(Component)]
struct Lamp(usize);
#[derive(Component)]
struct Cell(usize);

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (scene, frames, out) = (args[1].as_str(), args[2].parse().unwrap(), args[3].clone());
    if scene == "entities" {
        return entities(frames, &out);
    }
    let mut app = App::new();
    app.add_plugins(DefaultPlugins.set(WindowPlugin {
        primary_window: Some(Window {
            resolution: WindowResolution::new(320, 180),
            present_mode: PresentMode::AutoNoVsync,
            title: "Sprout comparison".into(),
            ..default()
        }),
        ..default()
    }))
    // Never slow down without the focus.
    .insert_resource(WinitSettings::continuous());
    let view = app.world_mut().resource_mut::<Assets<Image>>().add(Image::new_target_texture(
        1920,
        1080,
        TextureFormat::Rgba8UnormSrgb,
        None,
    ));
    let now = Instant::now();
    app.insert_resource(Run {
        frames,
        out,
        picture: args.get(4).cloned(),
        view,
        started: now,
        last: now,
        turn: 0,
        times: Vec::with_capacity(frames),
        ending: 0,
    });
    match scene {
        "sprites-still" => app.add_systems(Startup, make_sprites),
        "sprites" => app.add_systems(Startup, make_sprites).add_systems(Update, swap_colors),
        "night" => app
            .insert_resource(DirectionalLightShadowMap { size: 2048 })
            .insert_resource(PointLightShadowMap { size: 512 })
            .insert_resource(ClearColor(Color::srgb_u8(5, 7, 12)))
            .add_systems(Startup, make_night)
            .add_systems(Update, pose),
        _ => panic!("no such scene"),
    };
    app.add_systems(First, clock).run();
}

/// The time from the start of one frame to the start of the next.
fn clock(mut run: ResMut<Run>, mut commands: Commands, mut exit: MessageWriter<AppExit>) {
    let now = Instant::now();
    let spent = now - run.last;
    run.last = now;
    run.turn += 1;
    if run.times.len() < run.frames {
        // Bevy makes its pipelines in the background; the picture is empty until then.
        if run.turn > 30 && now - run.started > Duration::from_secs(6) {
            run.times.push(spent.as_micros());
        }
        return;
    }
    run.ending += 1;
    if run.ending == 1 {
        let lines: Vec<String> = run.times.iter().map(|t| t.to_string()).collect();
        std::fs::write(&run.out, lines.join("\n") + "\n").unwrap();
        if let Some(path) = &run.picture {
            commands.spawn(Screenshot::image(run.view.clone())).observe(save_to_disk(path.clone()));
        }
    }
    if run.picture.is_none() || run.ending > 400 {
        exit.write(AppExit::Success);
    }
}

fn entities(frames: usize, out: &str) {
    let mut world = World::new();
    world.spawn_batch((0..100_000).map(|_| Transform::default()));
    let mut schedule = Schedule::default();
    schedule.add_systems(|mut all: Query<&mut Transform>| {
        for mut t in &mut all {
            t.translation.x += 1.0;
        }
    });
    let mut lines = String::new();
    for turn in 0..frames + 20 {
        let start = Instant::now();
        schedule.run(&mut world);
        let spent = start.elapsed();
        if turn >= 20 {
            lines += &format!("{}\n", spent.as_nanos() as f64 / 1000.0);
        }
    }
    let sum: f64 = world.query::<&Transform>().iter(&world).map(|t| t.translation.x as f64).sum();
    assert_eq!(sum, 100_000.0 * (frames + 20) as f64);
    std::fs::write(out, lines).unwrap();
}

fn shade(cell: usize, turn: usize) -> Color {
    if (cell % 400 + cell / 400 + turn) % 2 == 0 { Color::srgb_u8(0x16, 0x87, 0x7a) } else { Color::srgb_u8(0xf6, 0xa5, 0x3b) }
}
fn make_sprites(mut commands: Commands, run: Res<Run>) {
    commands.spawn((Camera2d, Msaa::Off, RenderTarget::Image(run.view.clone().into())));
    commands.spawn_batch((0..100_000).map(|i| {
        (
            Sprite::from_color(shade(i, 0), Vec2::splat(4.0)),
            Transform::from_xyz((i % 400) as f32 * 4.0 - 798.0, (i / 400) as f32 * 4.0 - 498.0, 0.0),
            Cell(i),
        )
    }));
}
fn swap_colors(run: Res<Run>, mut all: Query<(&Cell, &mut Sprite)>) {
    let turn = run.turn;
    all.par_iter_mut().for_each(|(cell, mut sprite)| sprite.color = shade(cell.0, turn));
}

/// A repeatable number from 0 to 1.
fn chance(n: usize) -> f32 {
    let mut x = (n as u32 + 1).wrapping_mul(0x9E3779B1);
    x = (x ^ (x >> 15)).wrapping_mul(0x85EBCA77);
    x ^= x >> 13;
    (x >> 8) as f32 / 16777216.0
}
fn make_night(
    mut commands: Commands,
    run: Res<Run>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut paints: ResMut<Assets<StandardMaterial>>,
) {
    let block = meshes.add(Cuboid::from_length(1.0));
    let paint = [[0.8, 0.8, 0.8], [0.8, 0.5, 0.4], [0.4, 0.6, 0.8], [0.5, 0.75, 0.45]].map(|c: [f32; 3]| {
        paints.add(StandardMaterial {
            base_color: Color::linear_rgb(c[0], c[1], c[2]),
            perceptual_roughness: 0.7,
            ..default()
        })
    });
    commands.spawn((
        Mesh3d(block.clone()),
        MeshMaterial3d(paint[0].clone()),
        Transform::from_xyz(0.0, -0.5, 0.0).with_scale(Vec3::new(120.0, 1.0, 120.0)),
    ));
    for i in 0..10_000 {
        let tall = 0.3 + 1.2 * chance(i * 3);
        let wide = 0.3 + 0.3 * chance(i * 3 + 2);
        commands.spawn((
            Mesh3d(block.clone()),
            MeshMaterial3d(paint[i % 4].clone()),
            Transform::from_xyz((i % 100) as f32 - 49.5, tall * 0.5, (i / 100) as f32 - 49.5)
                .with_rotation(Quat::from_rotation_y(chance(i * 3 + 1) * 3.0))
                .with_scale(Vec3::new(wide, tall, wide)),
        ));
    }
    commands.spawn((
        DirectionalLight { color: Color::linear_rgb(0.6, 0.7, 1.0), illuminance: 1500.0, shadow_maps_enabled: true, ..default() },
        CascadeShadowConfigBuilder { num_cascades: 3, maximum_distance: 60.0, ..default() }.build(),
        Lamp(999),
    ));
    for i in 0..999 {
        if i < 4 {
            commands.spawn((
                SpotLight {
                    color: Color::linear_rgb(1.0, 0.85, 0.6),
                    intensity: 600_000.0,
                    range: 14.0,
                    inner_angle: 0.5,
                    outer_angle: 0.75,
                    shadow_maps_enabled: true,
                    ..default()
                },
                Lamp(i),
            ));
        } else {
            let color = if i < 7 {
                Color::linear_rgb(1.0, 0.6, 0.3)
            } else {
                Color::linear_rgb(0.2 + 0.8 * chance(i * 5 + 2), 0.2 + 0.8 * chance(i * 5 + 3), 0.2 + 0.8 * chance(i * 5 + 4))
            };
            commands.spawn((
                PointLight {
                    color,
                    intensity: if i < 7 { 250_000.0 } else { 20_000.0 },
                    range: if i < 7 { 10.0 } else { 4.0 },
                    shadow_maps_enabled: i < 7,
                    ..default()
                },
                Lamp(i),
            ));
        }
    }
    commands.spawn((
        Camera3d::default(),
        Projection::Perspective(PerspectiveProjection { fov: 1.0, near: 0.1, far: 150.0, ..default() }),
        RenderTarget::Image(run.view.clone().into()),
        ShadowLodOrigin,
        Hdr,
        Msaa::Off,
        Tonemapping::AcesFitted,
        Bloom::NATURAL,
        ScreenSpaceAmbientOcclusion { quality_level: ScreenSpaceAmbientOcclusionQualityLevel::Medium, ..default() },
        AmbientLight { color: Color::linear_rgb(0.5, 0.6, 0.8), brightness: 150.0, ..default() },
    ));
}
/// The camera and every light move in each frame.
fn pose(run: Res<Run>, mut lamps: Query<(&Lamp, &mut Transform)>, mut eye: Single<&mut Transform, (With<Camera3d>, Without<Lamp>)>) {
    let at = run.turn as f32 / 60.0;
    for (lamp, mut place) in &mut lamps {
        let i = lamp.0;
        if i == 999 {
            *place = Transform::IDENTITY.looking_to(Vec3::new(0.45 + 0.02 * (at * 0.7).sin(), -0.8, 0.35), Vec3::Y);
        } else if i < 7 {
            let (turn, away) = (i as f32 * 0.9 + at * 0.4, 6.0 + i as f32 * 2.5);
            let p = Vec3::new(turn.cos() * away, 4.0, 20.0 + turn.sin() * away);
            *place = Transform::from_translation(p).looking_to(Vec3::new(-turn.cos() * 0.4, -1.0, -turn.sin() * 0.4), Vec3::Y);
        } else {
            let sway = at + i as f32;
            place.translation = Vec3::new(
                chance(i * 5) * 100.0 - 50.0 + 0.5 * sway.sin(),
                1.4,
                chance(i * 5 + 1) * 100.0 - 50.0 + 0.5 * sway.cos(),
            );
        }
    }
    **eye = Transform::from_xyz(6.0 * (at * 0.5).sin(), 9.0, 42.0 + 3.0 * (at * 0.3).cos()).looking_at(Vec3::new(0.0, 0.0, 14.0), Vec3::Y);
}
