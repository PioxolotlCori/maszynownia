extends GutHookScript
## GUT skips a test script that does not load (parse error, unknown class) and still exits with 0.
## This post-run hook turns that, and a run without any test, into exit code 1.

const CONFIG_PATH := "res://.gutconfig.json"


func run() -> void:
	var config: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(CONFIG_PATH))
	var loaded: Dictionary[String, bool] = {}
	for script: Variant in gut.get_test_collector().scripts:
		loaded[script.path] = true
	var problems := PackedStringArray()
	for dir: String in config["dirs"]:
		for path: String in _test_scripts(dir, config["prefix"], config["suffix"]):
			if not loaded.has(path):
				problems.append("test script not loaded: " + path)
	if gut.get_test_count() == 0:
		problems.append("no test was run")
	for problem: String in problems:
		printerr("[gut_post_run] " + problem)
	if not problems.is_empty():
		set_exit_code(1)


func _test_scripts(dir: String, prefix: String, suffix: String) -> PackedStringArray:
	var found := PackedStringArray()
	for name: String in DirAccess.get_files_at(dir):
		if name.begins_with(prefix) and name.ends_with(suffix):
			found.append(dir.path_join(name))
	for name: String in DirAccess.get_directories_at(dir):
		found.append_array(_test_scripts(dir.path_join(name), prefix, suffix))
	return found
