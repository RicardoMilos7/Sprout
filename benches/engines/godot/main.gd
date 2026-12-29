# Written for this comparison from the numbers in Sprout's own benchmarks; nothing is copied from another project.
# godot --path . -- SCENE FRAMES OUT [PICTURE]
extends Node

const WARM := 180
var scene := ""
var frames := 0
var out := ""
var picture := ""
var times := PackedInt64Array()
var seen := 0
var last := 0
var view: SubViewport
# sprites
var many: MultiMesh
var colors: Array[PackedFloat32Array] = []
# night
var camera: Camera3D
var sun: DirectionalLight3D
var lamps: Array[Light3D] = []
var homes := PackedVector3Array()
# physics
var bodies: Array[Node] = []


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	scene = args[0]
	frames = int(args[1])
	out = args[2]
	picture = args[3] if args.size() > 3 else ""
	if scene in ["sprites", "night"]:
		view = SubViewport.new()
		view.size = Vector2i(1920, 1080)
		view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		add_child(view)
	call("make_" + scene)


func _process(_delta: float) -> void:
	# Physics scenes run with --fixed-fps 60: one step in each of these turns, without waiting.
	var now := Time.get_ticks_usec()
	if seen > WARM:
		times.append(now - last)
	last = now
	seen += 1
	if scene == "night":
		pose((seen - 1) / 60.0)
	elif scene == "sprites":
		many.buffer = colors[seen % 2]
	if times.size() == frames:
		finish()


func finish() -> void:
	set_process(false)
	for b in bodies:
		var asleep: bool = b.sleeping
		if asleep:
			fail("a body sleeps")
			return
	if picture != "":
		await RenderingServer.frame_post_draw
		view.get_texture().get_image().save_png(picture)
	var file := FileAccess.open(out, FileAccess.WRITE)
	for t in times:
		file.store_line(str(t))
	file.close()
	print("DONE ", scene, " ", RenderingServer.get_video_adapter_name(), " ", RenderingServer.get_current_rendering_driver_name(), " ", Engine.get_version_info().string)
	get_tree().quit()


func fail(why: String) -> void:
	printerr(why)
	get_tree().quit(1)


func chance(n: int) -> float:
	var x := ((n + 1) * 0x9E3779B1) & 0xFFFFFFFF
	x = ((x ^ (x >> 15)) * 0x85EBCA77) & 0xFFFFFFFF
	x = x ^ (x >> 13)
	return float(x >> 8) / 16777216.0


# 100,000 sprites in one MultiMesh, the quickest way Godot has. The two sets of values are made beforehand, so
# that the time of a script is not measured; each frame hands over all of them.
func make_sprites() -> void:
	many = MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_2D
	many.use_colors = true
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	many.mesh = quad
	many.instance_count = 100000
	for turn in 2:
		var values := PackedFloat32Array()
		values.resize(1200000)
		for i in 100000:
			var x := i % 400
			var y := i / 400
			var c := Color("16877a") if (x + y + turn) % 2 == 0 else Color("f6a53b")
			var at := i * 12
			values[at] = 4.0
			values[at + 3] = 160.0 + x * 4.0 + 2.0
			values[at + 5] = 4.0
			values[at + 7] = 40.0 + y * 4.0 + 2.0
			values[at + 8] = c.r
			values[at + 9] = c.g
			values[at + 10] = c.b
			values[at + 11] = 1.0
		colors.append(values)
	var node := MultiMeshInstance2D.new()
	node.multimesh = many
	view.add_child(node)


func make_night() -> void:
	view.positional_shadow_atlas_size = 2048
	var box := BoxMesh.new()
	var paints: Array[StandardMaterial3D] = []
	for c in [Color(0.8, 0.8, 0.8), Color(0.8, 0.5, 0.4), Color(0.4, 0.6, 0.8), Color(0.5, 0.75, 0.45)]:
		var m := StandardMaterial3D.new()
		m.albedo_color = c.linear_to_srgb()
		m.roughness = 0.7
		paints.append(m)
	place(box, paints[0], Vector3(0, -0.5, 0), 0.0, Vector3(120, 1, 120))
	for i in 10000:
		var tall := 0.3 + 1.2 * chance(i * 3)
		var wide := 0.3 + 0.3 * chance(i * 3 + 2)
		place(box, paints[i % 4], Vector3(i % 100 - 49.5, tall * 0.5, i / 100 - 49.5), chance(i * 3 + 1) * 3.0, Vector3(wide, tall, wide))
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color8(5, 7, 12)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.5, 0.6, 0.8)
	env.ambient_light_energy = 0.15
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.ssao_enabled = true
	env.ssao_radius = 0.5
	env.glow_enabled = true
	world.environment = env
	view.add_child(world)
	sun = DirectionalLight3D.new()
	sun.light_color = Color(0.6, 0.7, 1.0)
	sun.light_energy = 0.5
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 60.0
	view.add_child(sun)
	for i in 999:
		var lamp: Light3D
		if i < 4:
			lamp = SpotLight3D.new()
			lamp.spot_range = 14.0
			lamp.spot_angle = rad_to_deg(0.75)
			lamp.light_color = Color(1.0, 0.85, 0.6)
			lamp.light_energy = 3.0
		else:
			lamp = OmniLight3D.new()
			lamp.omni_range = 10.0 if i < 7 else 4.0
			lamp.light_color = Color(1.0, 0.6, 0.3) if i < 7 else Color(0.2 + 0.8 * chance(i * 5 + 2), 0.2 + 0.8 * chance(i * 5 + 3), 0.2 + 0.8 * chance(i * 5 + 4))
			lamp.light_energy = 1.5 if i < 7 else 0.25
		lamp.shadow_enabled = i < 7
		view.add_child(lamp)
		lamps.append(lamp)
		homes.append(Vector3(chance(i * 5) * 100.0 - 50.0, 1.4, chance(i * 5 + 1) * 100.0 - 50.0))
	camera = Camera3D.new()
	camera.fov = rad_to_deg(1.0)
	camera.near = 0.1
	camera.far = 150.0
	view.add_child(camera)
	pose(0.0)


func place(mesh: Mesh, paint: Material, at: Vector3, turn: float, size: Vector3) -> void:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = paint
	node.transform = Transform3D(Basis(Vector3.UP, turn) * Basis.from_scale(size), at)
	view.add_child(node)


# The camera and every light move in each frame.
func pose(at: float) -> void:
	var down := Vector3(0.45 + 0.02 * sin(at * 0.7), -0.8, 0.35)
	sun.basis = Basis.looking_at(down)
	for i in 7:
		var turn := i * 0.9 + at * 0.4
		var away := 6.0 + i * 2.5
		lamps[i].position = Vector3(cos(turn) * away, 4.0, 20.0 + sin(turn) * away)
		if i < 4:
			lamps[i].basis = Basis.looking_at(Vector3(-cos(turn) * 0.4, -1.0, -sin(turn) * 0.4))
	for i in range(7, 999):
		lamps[i].position = homes[i] + Vector3(0.5 * sin(at + i), 0, 0.5 * cos(at + i))
	camera.look_at_from_position(Vector3(6.0 * sin(at * 0.5), 9.0, 42.0 + 3.0 * cos(at * 0.3)), Vector3(0, 0, 14))


func make_bodies3d() -> void:
	solid(StaticBody3D.new(), sized_box(Vector3(80, 1, 80)), Vector3(0, -0.5, 0))
	var ball := SphereShape3D.new()
	ball.radius = 0.45
	var pill := CapsuleShape3D.new()
	pill.radius = 0.25
	pill.height = 0.9
	var shapes: Array[Shape3D] = [sized_box(Vector3.ONE * 0.9), ball, pill]
	for i in 1000:
		var layer := i / 100
		var body := RigidBody3D.new()
		body.can_sleep = false
		solid(body, shapes[i % 3], Vector3(i % 10 * 1.05 - 5.0 + layer % 3 * 0.2, layer * 1.1 + 0.8, i / 10 % 10 * 1.05 - 5.0 + layer % 2 * 0.3))
		bodies.append(body)


func sized_box(size: Vector3) -> BoxShape3D:
	var shape := BoxShape3D.new()
	shape.size = size
	return shape


func solid(body: PhysicsBody3D, shape: Shape3D, at: Vector3) -> void:
	var part := CollisionShape3D.new()
	part.shape = shape
	body.add_child(part)
	body.position = at
	add_child(body)


# One unit is 100 pixels here, as Godot's 2D physics is tuned for pixels; y points down.
func make_bodies2d() -> void:
	var slab := RectangleShape2D.new()
	slab.size = Vector2(13000, 100)
	flat(StaticBody2D.new(), slab, Vector2(0, 50))
	var ball := CircleShape2D.new()
	ball.radius = 45.0
	for i in 5000:
		var body := RigidBody2D.new()
		body.can_sleep = false
		flat(body, ball, Vector2(i % 100 * 105.0 - 5200.0, -(i / 100 * 105.0 + 80.0)))
		bodies.append(body)


func flat(body: PhysicsBody2D, shape: Shape2D, at: Vector2) -> void:
	var part := CollisionShape2D.new()
	part.shape = shape
	body.add_child(part)
	var feel := PhysicsMaterial.new()
	feel.friction = 0.4
	body.physics_material_override = feel
	body.position = at
	add_child(body)
